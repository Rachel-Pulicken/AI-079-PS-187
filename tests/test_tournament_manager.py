
import unittest
from datetime import date

from models.player import Player
from modules.player_manager import PlayerManager
from modules.tournament_manager import TournamentManager


class TestTournamentManager(unittest.TestCase):

    def setUp(self):
        self.player_manager = PlayerManager()
        self.manager = TournamentManager(self.player_manager)

        player1 = Player(
            player_id="P001",
            name="Rachel",
            title="",
            birth_date=date(2005, 6, 12),
            federation="IND",
            current_rating=1800
        )

        player2 = Player(
            player_id="P002",
            name="Guna",
            title="",
            birth_date=date(2005, 8, 10),
            federation="IND",
            current_rating=1700
        )

        self.player_manager.register_player(player1)
        self.player_manager.register_player(player2)

        self.manager.create_tournament(
            "T001", "Chess Championship", 5
        )

    def test_create_tournament(self):
        tournament = self.manager.get_tournament("T001")
        self.assertEqual(tournament.total_rounds, 5)

    def test_add_player(self):
        entry = self.manager.add_player_to_tournament("T001", "P001")
        self.assertEqual(entry.player_id, "P001")

    def test_duplicate_player(self):
        self.manager.add_player_to_tournament("T001", "P001")

        with self.assertRaises(ValueError):
            self.manager.add_player_to_tournament("T001", "P001")

    def test_start_tournament(self):
        self.manager.add_player_to_tournament("T001", "P001")
        self.manager.add_player_to_tournament("T001", "P002")

        tournament = self.manager.start_tournament("T001")

        self.assertEqual(tournament.status, "IN_PROGRESS")

    def test_cannot_add_after_start(self):
        self.manager.add_player_to_tournament("T001", "P001")
        self.manager.add_player_to_tournament("T001", "P002")
        self.manager.start_tournament("T001")

        with self.assertRaises(ValueError):
            self.manager.add_player_to_tournament("T001", "P001")

    def test_cannot_start_with_less_than_two_players(self):
        self.manager.add_player_to_tournament("T001", "P001")

        with self.assertRaises(ValueError):
            self.manager.start_tournament("T001")


if __name__ == "__main__":
    unittest.main()
