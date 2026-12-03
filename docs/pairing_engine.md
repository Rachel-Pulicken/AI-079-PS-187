# Swiss-System Pairing Engine

## Purpose and integration

`modules/pairing_engine.py` creates Swiss-system rounds from existing
`TournamentEntry` objects and returns the shared `models.pairing.Pairing`
objects. It does not duplicate or modify the player, tournament, game, or
pairing models.

Rachel's setup flow should rank tournament entries before the first round:

```python
ranked_entries = InitialRanking(player_manager).rank_entries(entries)
pairings = generate_round_pairings(
    ranked_entries,
    round_number=1,
    bye_points=tournament.bye_points,
)
```

For later rounds, pass the same entries with updated points, initial rank,
withdrawal status, and pairing histories. Players are identified through
their tournament-entry IDs in `Pairing` and through player IDs in opponent
history.

The engine commits successful round state to its entries: it records each
opponent and colour, records a `round:DOWN` or `round:NONE` float marker,
marks a bye as received, and adds the configured bye value to the bye
recipient's points.

**The results/standings module must not award the same bye points again.**
The pairing engine awards bye points directly to `TournamentEntry.points`.
Pramith's results module should use the points already updated by the pairing
engine, and must not add another bye award. It must also not duplicate the
opponent, colour, or float-history updates. Game results and forfeits remain
the results module's responsibility.

## Workflow

1. Exclude withdrawn entries and form descending score groups, preserving
   each group's `initial_rank` order.
2. If the active field is odd, search score groups from lowest to highest.
   Select the lowest-ranked player who has not received a bye from the first
   group with an eligible player. If every active player has already received
   a bye, stop with `PairingError`.
3. Split each even group into S1 (upper half) and S2 (lower half). Try natural
   pairings S1[i] vs S2[i].
4. Search cross-half pairings in lexicographic order of the complete exchange
   vector, using each player's original S2 position. Pairings never fall back
   to same-half opponents. When a downfloater's highest-ranked legal opponent
   is initially in the same half, exchange their half membership with the
   smallest positional change, then continue with cross-half pairings.
5. For odd score groups, try a legal downfloater into the next score group.
   Candidate floaters are considered by the rank of their highest-ranked
   legal opponent, followed by the lower-ranked candidate. Cascading floats
   are resolved recursively. A player already floated down in the previous
   round cannot float again.
6. Pair each prospective game and select a legal orientation according to
   colour due, alternation, rank, three-in-a-row, and colour-balance rules.
7. Validate full coverage, opponent history, colours, float restrictions,
   bye eligibility, and board numbers before committing entry history.

The search is deterministic. Rematch and colour constraints are hard
constraints; the engine raises an informative `PairingError` if no
alternative works.

## Public functions and class

- `form_score_groups(entries)` returns active entries in descending score
  groups, sorted by initial rank within each group.
- `split_s1_s2(score_group)` returns the upper and lower halves. For an odd
  input S1 receives the extra entry; the main pairing workflow floats one
  player before pairing an odd group.
- `validate_no_rematches(pairings, entries)` checks each non-bye against both
  players' complete opponent histories.
- `assign_colours(first, second)` returns `(white_entry_id, black_entry_id)`
  or raises `PairingError`.
- `select_bye(entries)` returns the lowest-ranked bye-eligible entry in the
  lowest score group that contains an eligible player, or raises
  `PairingError` if all active players have already received a bye.
- `SwissPairingEngine(bye_points=1.0)` offers `generate_round_pairings` and
  `handle_floaters`.
- `generate_round_pairings(entries, round_number, bye_points=1.0)` is the
  convenience entry point.
- `handle_floaters(score_groups, round_number)` returns the planned matches
  and downfloaters, or raises when no valid progression exists.
- `validate_final_pairings(pairings, active_entries, round_number, floaters)`
  checks an uncommitted pairing result before use.

`Pairing` objects use sequential boards and `R{round}-B{board}` IDs.
An unpaired bye has `pairing_type="BYE"` and its entry in
`white_entry_id`; normal boards retain the existing default pairing type.

## Backtracking and floaters

Within a score group, the matcher tries S1 entries in rank order and
considers S2 candidates by their displacement from the original natural
position. It keeps original S2 indices throughout the search. Depth-first
backtracking in this complete lexicographic order returns the globally
smallest legal complete exchange. Each candidate is rejected if the opponent
has already been played or no legal colour orientation exists. Pairings
always remain cross-half; if no complete S1/S2 matching exists, the engine
raises `PairingError`.

When a group is odd, the recursive group solver temporarily removes a
candidate downfloater and pairs the remaining players. It then adds that
floater to the next score group and tests the resulting matching. A candidate
is only accepted if the cascade through all remaining groups succeeds. This
avoids committing to a local float that makes a later group impossible.
Floater eligibility considers every entry in the next score group, not just
one presumed half. Legal opponents are tried in initial-rank order; if the
highest-ranked legal opponent is in the same half, a minimal half-membership
exchange is attempted so the resulting game still crosses S1/S2.

## Colour allocation

History accepts `WHITE`/`BLACK` (or `W`/`B`). A player's due colour is the
opposite of their last recorded colour. If both are due the same colour, the
higher-ranked player is assigned that colour when legal. With no colour
history, the higher-ranked player is assigned White. Legal assignments must
keep each player's colour balance in [-2, +2] and avoid a third consecutive
game with the same colour. The legal preference is relaxed only when the
preferred orientation violates a hard colour constraint.

## Testing

Run the new tests and existing suite from the repository root:

```powershell
python -m pytest -q
```

The project also supports its existing unittest tests:

```powershell
python -m unittest discover -s tests -v
```

## Known limitations and unresolved integration points

- `TournamentEntry.float_history` has no documented encoding in the existing
  model. This module writes `"<round>:DOWN"` and `"<round>:NONE"` and accepts
  legacy `DOWN`-style markers as a previous-round downfloat. Other modules
  should preserve this convention.
- `TournamentEntry.has_received_bye` is a boolean, so the model does not
  retain which round awarded a bye. The generator updates it and rejects a
  second bye.
- The engine awards bye points immediately because the existing `Pairing`
  model has no field for the award. Pramith's result/standings code must use
  the points already applied, rather than adding the bye score again.
- `validate_final_pairings` is intended for uncommitted pairings. The
  generator validates internally before committing opponent and colour
  histories; calling the validator on those same entries afterward naturally
  sees the newly recorded opponent as historical.
- Forfeit scoring, rating eligibility, and Sonneborn-Berger treatment are
  intentionally not implemented here. They belong to the result and
  standings modules.
- Initial ranking is deliberately not recalculated by the engine. Rachel's
  `InitialRanking.rank_entries` should run before pairing, leaving
  `initial_rank` populated on tournament entries.
