
# Rachel – Phase 1 Implementation

## 1. Responsibilities

Rachel was responsible for the project foundation and initial tournament setup.

Completed modules:
- Shared data models
- Player registration
- Tournament configuration
- Initial player ranking
- Integration testing

## 2. Shared Data Models

Located in the `models/` directory.

- Player: Stores player information, ratings and chess title.
- Tournament: Stores tournament configuration and status.
- TournamentEntry: Stores a player's participation in a tournament.
- Pairing: Represents a pairing between players.
- Game: Stores game results and rating eligibility.
- Round: Stores round pairings and games.

## 3. Player Management

File: `modules/player_manager.py`

Class: `PlayerManager`

Methods:
- register_player(player)
- get_player(player_id)
- get_all_players()
- player_exists(player_id)

Duplicate player IDs are rejected.

## 4. Tournament Management

File: `modules/tournament_manager.py`

Class: `TournamentManager`

Methods:
- create_tournament(tournament_id, name, total_rounds, bye_points)
- get_tournament(tournament_id)
- add_player_to_tournament(tournament_id, player_id)
- get_tournament_players(tournament_id)
- start_tournament(tournament_id)
- complete_tournament(tournament_id)

Players must already be registered before being added to a tournament.

## 5. Initial Player Ranking

File: `modules/initial_ranking.py`

Class: `InitialRanking`

Method:
- rank_entries(entries)

Ranking rules:
1. Rated players appear before unrated players.
2. Higher ratings receive higher positions.
3. Chess title breaks equal-rating ties.
4. Alphabetical order breaks remaining ties.
5. Unrated players are placed last.

Unrated players retain their unrated status but use a pairing rating of 1000.

## 6. Integration and Testing

Test files:
- test_player_manager.py
- test_tournament_manager.py
- test_initial_ranking.py
- test_integration.py

Run the complete test suite with:

```sh
python3 -m unittest discover -s tests -v
```

## 7. Handoff to Other Team Members

### Gunavathy
Can use:
- Player model
- Tournament model
- TournamentEntry model
- Initial ranking
- Player and tournament managers

These provide the player and tournament information needed by the Swiss pairing engine.

### Pramith
Can use:
- Player model
- Tournament model
- TournamentEntry model
- Pairing and Game models
- Round model

These provide the foundation for result management, standings and Elo calculations.

## 8. Development Status

Rachel's Phase 1 implementation, automated tests and initial integration have been completed.

Phase 3 adds result management, tie-break standings, Elo rating calculations,
and report formatting on top of the existing pairing engine and models.

## Phase 3 – Results, Standings and Ratings

- `modules/result_manager.py` records game outcomes, forfeits, byes, and
  withdrawals. Bye points are awarded by the pairing engine and are not added
  again when the bye is recorded.
- `modules/standings.py` calculates Buchholz Cut-1, Buchholz,
  Sonneborn-Berger, and wins, then applies the documented standings order.
- `modules/elo_rating.py` calculates event rating changes and provisional
  ratings. Forfeits marked by the result manager do not count for Elo.
- `modules/reports.py` formats pairings, standings, and rating reports.

Run the full test suite with:

```sh
python3 -m unittest discover -s tests -v
```
