
from models.player import Player


class PlayerManager:

    def __init__(self):
        # Stores all registered players
        self.players = {}

    def register_player(self, player: Player):
        # Check duplicate player ID
        if player.player_id in self.players:
            raise ValueError("Player ID already exists")

        # Store player
        self.players[player.player_id] = player

        return player

    def get_player(self, player_id: str):
        # Retrieve player using ID
        if player_id not in self.players:
            raise ValueError("Player not found")

        return self.players[player_id]

    def get_all_players(self):
        return list(self.players.values())

    def player_exists(self, player_id: str):
        return player_id in self.players
