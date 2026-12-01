
import unittest
from datetime import date

from models.player import Player
from modules.player_manager import PlayerManager
from modules.tournament_manager import TournamentManager
from modules.initial_ranking import InitialRanking


class TestRachelIntegration(unittest.TestCase):

    def setUp(self):
        # Initialize managers
        self.player_manager = PlayerManager()
        self.tournament_manager = TournamentManager(
            self.player_manager
        )
        self.ranking_manager = InitialRanking(
            self.player_manager
        )

    def test_complete_tournament_setup_workflow(self):

        # STEP 1: Register players
        players = [
            Player("P001", "Rachel", "IM", date(2005, 6, 12),
                   "IND", 1800),
            Player("P002", "Anson", "GM", date(2005, 4, 10),
                   "IND", 1900),
            Player("P003", "Guna", "", date(2005, 8, 10),
                   "IND", None)
        ]

        for player in players:
            self.player_manager.register_player(player)

        self.assertEqual(
            len(self.player_manager.get_all_players()), 3
        )

        # STEP 2: Create tournament
        tournament = self.tournament_manager.create_tournament(
            "T001",
            "Chess Championship",
            5,
            1.0
        )

        self.assertEqual(tournament.name, "Chess Championship")

        # STEP 3: Add players to tournament
        for player in players:
            self.tournament_manager.add_player_to_tournament(
                "T001", player.player_id
            )

        entries = self.tournament_manager.get_tournament_players(
            "T001"
        )

        self.assertEqual(len(entries), 3)

        # STEP 4: Generate initial ranking
        ranked_entries = self.ranking_manager.rank_entries(entries)

        self.assertEqual(
            [entry.player_id for entry in ranked_entries],
            ["P002", "P001", "P003"]
        )

        self.assertEqual(
            [entry.initial_rank for entry in ranked_entries],
            [1, 2, 3]
        )

        # STEP 5: Verify unrated player's pairing rating
        unrated_player = self.player_manager.get_player("P003")

        self.assertIsNone(unrated_player.current_rating)
        self.assertEqual(unrated_player.pairing_rating, 1000)

        # STEP 6: Start tournament
        started_tournament = (
            self.tournament_manager.start_tournament("T001")
        )

        self.assertEqual(started_tournament.status, "IN_PROGRESS")


if __name__ == "__main__":
    unittest.main()
