# Swiss-System Chess Tournament Manager

## Project structure

- `models/` – shared data models: `Player`, `Tournament`, `TournamentEntry`,
  `Pairing`, `Game`, `Round`.
- `modules/` – tournament logic (see below).
- `docs/pairing_engine.md` – detailed notes on the Swiss pairing engine.
- `docs/decision_log.md` – team implementation decisions (DEC-01 to DEC-09).
- `main.py` – end-to-end example of the full tournament workflow.
- `tests/` – unit and integration tests.

## Tournament workflow

`main.py` shows how the modules work together. Run it with:

```sh
python3 main.py
```

1. **Setup (Phase 1, Rachel)** – register players with `PlayerManager`, create
   the tournament and add players with `TournamentManager`, then order the
   entries with `InitialRanking.rank_entries()`. Players must be registered
   before joining a tournament, and duplicate player IDs are rejected.
   Ranking order: rated players before unrated, higher rating, chess title,
   then name. Unrated players use a pairing rating of 1000.
2. **Pairing (Phase 2, Gunavathy)** – each round,
   `SwissPairingEngine.generate_round_pairings()` returns the round's
   `Pairing` objects and records opponents, colours, floats and byes on the
   entries. **It awards the bye points itself.**
3. **Results (Phase 3, Pramith)** – create a `Game` for every non-bye pairing
   and record it with `ResultManager.record_result()` (or `record_forfeit()`,
   `withdraw()`). Record byes with result `"BYE"`: this only checks the bye,
   because the pairing engine has already added its points. Forfeits are
   marked as not counting for Elo.
4. **Standings** – `calculate_standings()` ranks entries by points,
   Buchholz Cut-1, Buchholz, Sonneborn-Berger and wins. A withdrawn
   player's missed rounds count as virtual opponents (DEC-07).
5. **Ratings** – once all rounds are done, build each player's games with
   `rated_games_for_entry()` **before** applying any change, so every game
   uses the opponent's pre-event rating. Then call `apply_event_rating()` for
   each player, passing the tournament's `end_date` as `as_of` (DEC-09):
   - Rated players get one rounded event change. K-factor: 10 once the player
     has ever reached 2400 (this comes first, DEC-08), otherwise 40 with fewer
     than 30 rated games or for under-18s below 2300, otherwise 20.
   - Unrated players get a provisional rating once they have at least 5
     eligible games and at least 0.5 points. Until then their eligible games
     are kept in `Player.pending_unrated_games` and counted in later
     tournaments.
   - Every rated event is added to `Player.rating_history` as a
     `RatingChange`: previous rating, new rating, change, K-factor, actual and
     expected score totals, and tournament ID.
6. **Reports** – `modules/reports.py` formats pairings, standings and rating
   changes. Pass the players to show names instead of player IDs.

## Tests

```sh
python3 -m unittest discover -s tests -v
```
