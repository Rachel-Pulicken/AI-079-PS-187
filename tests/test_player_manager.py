
import unittest
from datetime import date

from models.player import Player
from modules.player_manager import PlayerManager


class TestPlayerManager(unittest.TestCase):

    def setUp(self):
        self.manager = PlayerManager()

        self.player = Player(
            player_id="P001",
            name="Rachel",
            title="",
            birth_date=date(2005, 6, 12),
            federation="IND",
            current_rating=1800,
            peak_rating=1900,
            rated_games_count=40
        )

    def test_register_player(self):
        self.manager.register_player(self.player)

        self.assertTrue(
            self.manager.player_exists("P001")
        )

    def test_duplicate_player(self):
        self.manager.register_player(self.player)

        with self.assertRaises(ValueError):
            self.manager.register_player(self.player)

    def test_get_player(self):
        self.manager.register_player(self.player)

        result = self.manager.get_player("P001")

        self.assertEqual(result.name, "Rachel")

    def test_get_all_players(self):
        self.manager.register_player(self.player)

        self.assertEqual(len(self.manager.get_all_players()), 1)

    def test_player_not_found(self):
        with self.assertRaises(ValueError):
            self.manager.get_player("P999")


if __name__ == "__main__":
    unittest.main()
