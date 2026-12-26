# Decision Log

Team implementation decisions. These are project conventions, not claims
about official FIDE rules. DEC-07 to DEC-09 were agreed while no faculty
clarification was available.

## DEC-01 – Title-based tie-breaking

When players have equal ratings in the initial ranking, the higher chess title
ranks first: GM, IM, WGM, FM, WIM, CM, WFM, WCM, then no title. Remaining ties
are broken alphabetically by name.

Implemented in `modules/initial_ranking.py` (`InitialRanking.TITLE_ORDER`).

## DEC-02 – Systematic pairing exchanges

When the natural S1/S2 pairing is not legal, the pairing engine searches
exchanges systematically and uses the smallest valid change.

Implemented in `modules/pairing_engine.py`; see `docs/pairing_engine.md`.

## DEC-03 – To be confirmed

Details not found in the repository or earlier project files.

## DEC-04 – Draws in provisional ratings

Draws count towards provisional eligibility (at least 5 games and at least
0.5 points), but not towards wins or losses in the provisional rating formula
`Rp = Ra + 400 × (W − L) / n`.

Implemented in `modules/elo_rating.py` (`calculate_provisional_rating`).

## DEC-05 – To be confirmed

Details not found. Earlier report code referred to it as "colour exception".

## DEC-06 – To be confirmed

Details not found in the repository or earlier project files.

## DEC-07 – Withdrawal Buchholz (BR-88)

- BR-88 is handled separately from BR-65.
- A withdrawn player scores zero points for every unplayed round after
  withdrawing and is never paired again.
- Each missed round counts as a game against a virtual opponent in Buchholz
  calculations.
- The virtual opponent's score is the withdrawn player's own score at that
  round. This is a team convention, consistent with BR-65.
- Implemented in `modules/standings.py`. Test:
  `test_br88_withdrawn_player_missed_rounds_are_virtual_opponents`.

## DEC-08 – K-factor priority

1. K=10 if the player has ever reached 2400, even with fewer than 30 rated
   games.
2. Otherwise K=40 with fewer than 30 rated games, or for a player under 18
   rated below 2300.
3. Otherwise K=20 below 2400, and K=10 at or above 2400.

Implemented in `modules/elo_rating.py` (`k_factor`). Tests:
`test_k_factor_rules`, `test_k_factor_past_2400_beats_fewer_than_30_games`.

## DEC-09 – Event date for age-based K-factor

- `Tournament` has an `end_date`.
- The tournament's `end_date` is passed as `as_of` to `apply_event_rating()`,
  so a player's age is worked out on the event date.
- Test: `test_age_k_factor_uses_tournament_end_date`.
