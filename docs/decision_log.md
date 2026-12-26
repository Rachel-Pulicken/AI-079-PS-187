# Decision Log

Team implementation decisions agreed while no faculty clarification was
available. These are project conventions, not claims about official FIDE rules.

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
