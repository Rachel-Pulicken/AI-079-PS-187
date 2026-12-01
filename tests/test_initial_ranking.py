
import unittest
from datetime import date

from models.player import Player
from models.tournament_entry import TournamentEntry
from modules.player_manager import PlayerManager
from modules.initial_ranking import InitialRanking


class TestInitialRanking(unittest.TestCase):

    def setUp(self):
        self.player_manager = PlayerManager()
        self.ranking = InitialRanking(self.player_manager)

        players = [
            Player("P1", "Rachel", "IM", date(2005, 6, 12),
                   "IND", 1800),
            Player("P2", "Anson", "GM", date(2005, 4, 10),
                   "IND", 1800),
            Player("P3", "Guna", "", date(2005, 8, 10),
                   "IND", 1900),
            Player("P4", "Pramith", "", date(2005, 3, 15),
                   "IND", None)
        ]

        for player in players:
            self.player_manager.register_player(player)

        self.entries = [
            TournamentEntry(f"T1_{pid}", pid, "T1")
            for pid in ["P1", "P2", "P3", "P4"]
        ]

    def test_highest_rating_first(self):
        result = self.ranking.rank_entries(self.entries)
        self.assertEqual(result[0].player_id, "P3")

    def test_title_breaks_equal_rating_tie(self):
        result = self.ranking.rank_entries(self.entries)
        self.assertEqual(result[1].player_id, "P2")

    def test_unrated_players_come_last(self):
        result = self.ranking.rank_entries(self.entries)
        self.assertEqual(result[-1].player_id, "P4")

    def test_initial_rank_is_assigned(self):
        result = self.ranking.rank_entries(self.entries)
        self.assertEqual(
            [entry.initial_rank for entry in result],
            [1, 2, 3, 4]
        )

    def test_unrated_pairing_rating(self):
        player = self.player_manager.get_player("P4")
        self.assertEqual(player.pairing_rating, 1000)



    def test_alphabetical_order_for_same_rating_and_title(self):
        player1 = Player(
            "P5", "Anson", "FM", date(2005, 1, 1), "IND", 1600
        )
        player2 = Player(
            "P6", "Rachel", "FM", date(2005, 1, 1), "IND", 1600
        )

        self.player_manager.register_player(player1)
        self.player_manager.register_player(player2)

        entries = [
            TournamentEntry("T1_P6", "P6", "T1"),
            TournamentEntry("T1_P5", "P5", "T1")
        ]

        result = self.ranking.rank_entries(entries)

        self.assertEqual(result[0].player_id, "P5")
        self.assertEqual(result[1].player_id, "P6")

    def test_unrated_players_sorted_alphabetically(self):
        player1 = Player(
            "P7", "Zara", "", date(2005, 1, 1), "IND", None
        )
        player2 = Player(
            "P8", "Anson", "", date(2005, 1, 1), "IND", None
        )

        self.player_manager.register_player(player1)
        self.player_manager.register_player(player2)

        entries = [
            TournamentEntry("T1_P7", "P7", "T1"),
            TournamentEntry("T1_P8", "P8", "T1")
        ]

        result = self.ranking.rank_entries(entries)

        self.assertEqual(result[0].player_id, "P8")
        self.assertEqual(result[1].player_id, "P7")
if __name__ == "__main__":
    unittest.main()
