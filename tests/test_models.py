
from datetime import date

from models.player import Player
from models.tournament import Tournament
from models.tournament_entry import TournamentEntry
from models.pairing import Pairing
from models.game import Game
from models.round import Round


# Create a player
player = Player(
    player_id="P001",
    name="Rachel",
    title="",
    birth_date=date(2005, 6, 12),
    federation="IND",
    current_rating=1800,
    peak_rating=1900,
    rated_games_count=40
)

print("Player:", player.name)
print("Is rated:", player.is_rated)


# Create a tournament
tournament = Tournament(
    tournament_id="T001",
    name="Chess Championship",
    total_rounds=5
)

print("Tournament:", tournament.name)


# Create a tournament entry
entry = TournamentEntry(
    entry_id="E001",
    player_id="P001",
    tournament_id="T001"
)

print("Initial points:", entry.points)


# Create a pairing
pairing = Pairing(
    pairing_id="PAIR001",
    round_number=1,
    board_number=1,
    white_entry_id="E001",
    black_entry_id="E002"
)

print("Is bye:", pairing.is_bye)


# Create a game and round
game = Game(
    game_id="G001",
    pairing_id="PAIR001"
)

round_one = Round(round_number=1)
round_one.add_pairing(pairing)

print("Number of pairings:", len(round_one.pairings))
print("All models created successfully!")
