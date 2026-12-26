import unittest
from datetime import date
from unittest.mock import patch

from models.game import Game
from models.pairing import Pairing
from models.player import Player
from models.round import Round
from models.tournament_entry import TournamentEntry
from modules.elo_rating import (
    RatedGame,
    apply_event_rating,
    calculate_event_rating_change,
    calculate_provisional_rating,
    expected_score,
    k_factor,
    rated_games_for_entry,
    round_rating_change,
)
from modules.pairing_engine import SwissPairingEngine
from modules.reports import (
    format_rating_report,
    format_round_pairings,
    format_standings,
)
from modules.result_manager import ResultManager
from modules.standings import calculate_standings
from modules.tournament_manager import TournamentManager


def make_players(count, rating=1800):
    return [
        Player(
            player_id=f"P{index}",
            name=f"Player {index}",
            title="",
            birth_date=date(1990, 1, 1),
            federation="IND",
            current_rating=rating,
            rated_games_count=40,
        )
        for index in range(count)
    ]


def make_entries(count):
    return [
        TournamentEntry(f"E{index}", f"P{index}", "T1")
        for index in range(count)
    ]


def make_round(number, results):
    round_ = Round(number)
    for board, (white, black, result, is_forfeit) in enumerate(results, start=1):
        pairing = Pairing(
            f"R{number}-B{board}", number, board, white.entry_id, black.entry_id
        )
        game = Game(
            f"G{number}-B{board}",
            pairing.pairing_id,
            result=result,
            is_forfeit=is_forfeit,
            counts_for_elo=not is_forfeit,
        )
        round_.pairings.append(pairing)
        round_.games.append(game)
    return round_


class TestResultManager(unittest.TestCase):
    def setUp(self):
        self.manager = ResultManager()
        self.entries = make_entries(3)

    def test_records_wins_and_draws(self):
        pairing = Pairing("A", 1, 1, "E0", "E1")
        game = Game("G1", "A")

        self.manager.record_result(pairing, game, self.entries, "1-0")
        self.assertEqual((self.entries[0].points, self.entries[1].points), (1, 0))
        self.assertEqual((self.entries[0].wins, self.entries[1].wins), (1, 0))

        draw_pairing = Pairing("B", 1, 2, "E1", "E2")
        draw_game = Game("G2", "B")
        self.manager.record_result(
            draw_pairing, draw_game, self.entries, "0.5-0.5"
        )
        self.assertEqual((self.entries[1].points, self.entries[2].points), (0.5, 0.5))
        self.assertEqual((self.entries[1].wins, self.entries[2].wins), (0, 0))
        self.assertEqual(draw_game.result, "1/2-1/2")

    def test_duplicate_result_submission_is_rejected(self):
        pairing = Pairing("A", 1, 1, "E0", "E1")
        game = Game("G1", "A")
        self.manager.record_result(pairing, game, self.entries, "1-0")

        with self.assertRaises(ValueError):
            self.manager.record_result(pairing, game, self.entries, "0-1")

        self.assertEqual(game.result, "1-0")
        self.assertEqual((self.entries[0].points, self.entries[1].points), (1, 0))
        self.assertEqual((self.entries[0].wins, self.entries[1].wins), (1, 0))

    def test_invalid_results_are_rejected_without_changes(self):
        pairing = Pairing("A", 1, 1, "E0", "E1")
        game = Game("G1", "A")
        for result in ("2-0", "1-1", "win", "", "BYE"):
            with self.subTest(result=result):
                with self.assertRaises(ValueError):
                    self.manager.record_result(pairing, game, self.entries, result)
        with self.assertRaises(ValueError):
            self.manager.record_result(
                Pairing("BYE", 1, 2, "E2", None, pairing_type="BYE"),
                None, self.entries, "1-0",
            )
        with self.assertRaises(ValueError):
            self.manager.record_result(pairing, Game("G2", "OTHER"), self.entries, "1-0")

        self.assertIsNone(game.result)
        self.assertEqual([entry.points for entry in self.entries], [0, 0, 0])

    def test_forfeit_scores_win_but_is_not_elo_rated(self):
        pairing = Pairing("A", 1, 1, "E0", "E1")
        game = Game("G1", "A")

        self.manager.record_forfeit(pairing, game, self.entries, "E1")

        self.assertEqual(game.result, "0-1")
        self.assertTrue(game.is_forfeit)
        self.assertFalse(game.counts_for_elo)
        self.assertEqual((self.entries[0].points, self.entries[1].points), (0, 1))
        self.assertEqual((self.entries[0].wins, self.entries[1].wins), (0, 1))

    def test_bye_record_does_not_double_count_engine_award(self):
        entries = self.entries
        pairings = SwissPairingEngine(bye_points=0.5).generate_round_pairings(
            entries, 1
        )
        bye = next(pairing for pairing in pairings if pairing.is_bye)
        bye_entry = next(
            entry for entry in entries if entry.entry_id == bye.white_entry_id
        )
        points_after_pairing = bye_entry.points

        self.manager.record_bye(bye, entries)

        self.assertEqual(points_after_pairing, 0.5)
        self.assertEqual(bye_entry.points, points_after_pairing)
        self.assertTrue(bye_entry.has_received_bye)

    def test_withdrawal_round_is_recorded_and_future_pairing_excludes_entry(self):
        entries = make_entries(4)
        withdrawn = self.manager.withdraw(entries[0], 2)

        pairings = SwissPairingEngine().generate_round_pairings(entries, 3)

        self.assertTrue(withdrawn.withdrawn)
        self.assertEqual(withdrawn.withdrawal_round, 2)
        self.assertNotIn(
            withdrawn.entry_id,
            {
                entry_id
                for pairing in pairings
                for entry_id in (pairing.white_entry_id, pairing.black_entry_id)
            },
        )

    def test_round_four_after_round_three_withdrawal_pairs_odd_field(self):
        entries = make_entries(8)
        # Seed the state from three completed rounds without rerunning pairing
        # workflow, so this test isolates withdrawal handling for round four.
        for index, entry in enumerate(entries):
            entry.colour_history = (
                ["WHITE", "BLACK", "WHITE"]
                if index % 2 == 0
                else ["BLACK", "WHITE", "BLACK"]
            )
            entry.float_history = ["1:NONE", "2:NONE", "3:NONE"]
        withdrawn = self.manager.withdraw(entries[0], 3)
        score_before_round_four = withdrawn.points

        pairings = SwissPairingEngine().generate_round_pairings(entries, 4)
        paired_ids = {
            entry_id
            for pairing in pairings
            for entry_id in (pairing.white_entry_id, pairing.black_entry_id)
            if entry_id is not None
        }

        self.assertEqual(sum(pairing.is_bye for pairing in pairings), 1)
        self.assertEqual(paired_ids, {entry.entry_id for entry in entries[1:]})
        self.assertEqual(withdrawn.points, score_before_round_four)


class TestStandings(unittest.TestCase):
    def test_buchholz_cut1_buchholz_sonneborn_berger_and_wins(self):
        players = make_players(4)
        entries = make_entries(4)
        rounds = [
            make_round(
                1,
                [
                    (entries[0], entries[1], "1-0", False),
                    (entries[2], entries[3], "1/2-1/2", False),
                ],
            ),
            make_round(
                2,
                [
                    (entries[0], entries[2], "0-1", False),
                    (entries[1], entries[3], "1-0", False),
                ],
            ),
        ]
        entries[0].wins = 1
        entries[1].wins = 1
        entries[2].wins = 1
        standings = calculate_standings(entries, players, rounds)
        by_player = {standing.entry.player_id: standing for standing in standings}

        self.assertEqual(by_player["P0"].points, 1.0)
        self.assertEqual(by_player["P0"].buchholz, 2.5)
        self.assertEqual(by_player["P0"].buchholz_cut1, 1.5)
        self.assertEqual(by_player["P0"].sonneborn_berger, 1.0)
        self.assertEqual(by_player["P2"].sonneborn_berger, 1.25)
        self.assertEqual(by_player["P2"].wins, 1)

    def test_bye_and_forfeit_use_virtual_buchholz_opponents(self):
        players = make_players(3)
        entries = make_entries(3)
        bye = Pairing("R1-B2", 1, 2, "E2", None, pairing_type="BYE")
        entries[2].has_received_bye = True
        pairing = Pairing("R1-B1", 1, 1, "E0", "E1")
        game = Game("G1", pairing.pairing_id, result="1-0", is_forfeit=True,
                    counts_for_elo=False)
        round_two_pairing = Pairing("R2-B1", 2, 1, "E1", "E2")
        round_two_game = Game(
            "G2", round_two_pairing.pairing_id, result="1-0"
        )
        round_one = Round(1, pairings=[pairing, bye], games=[game])
        round_two = Round(
            2, pairings=[round_two_pairing], games=[round_two_game]
        )

        standings = calculate_standings(
            entries, players, [round_one, round_two], total_rounds=2,
            bye_points=0.5
        )
        by_player = {standing.entry.player_id: standing for standing in standings}

        self.assertEqual(by_player["P0"].buchholz, 1.0)
        self.assertEqual(by_player["P1"].buchholz, 0.5)
        self.assertEqual(by_player["P2"].points, 0.5)
        self.assertEqual(by_player["P2"].buchholz, 1.5)
        self.assertEqual(by_player["P0"].sonneborn_berger, 0.0)

    def test_unplayed_rounds_after_withdrawal_are_virtual_opponents(self):
        players = make_players(2)
        entries = make_entries(2)
        entries[0].withdrawn = True
        entries[0].withdrawal_round = 1
        rounds = [make_round(1, [(entries[0], entries[1], "1-0", False)])]

        standings = calculate_standings(
            entries, players, rounds, total_rounds=3
        )
        by_player = {standing.entry.player_id: standing for standing in standings}

        # Round 1 opponent score is 0; rounds 2 and 3 are virtual scores of 1.
        self.assertEqual(by_player["P0"].buchholz, 2.0)
        self.assertEqual(by_player["P1"].buchholz, 1.0)

    def test_br88_withdrawn_player_missed_rounds_are_virtual_opponents(self):
        players = make_players(3)
        entries = make_entries(3)
        manager = ResultManager()
        round_one = make_round(1, [(entries[0], entries[1], "1-0", False)])
        round_one.pairings.append(
            Pairing("R1-B2", 1, 2, "E2", None, pairing_type="BYE")
        )
        entries[0].points = 1.0
        manager.withdraw(entries[0], 1)

        # Zero points for future rounds: no game can be recorded for E0.
        with self.assertRaises(ValueError):
            manager.record_result(
                Pairing("R2-B1", 2, 1, "E0", "E1"), Game("X", "R2-B1"),
                entries, "1-0",
            )
        self.assertEqual(entries[0].points, 1.0)

        rounds = [
            round_one,
            make_round(2, [(entries[1], entries[2], "1/2-1/2", False)]),
            make_round(3, [(entries[2], entries[1], "1-0", False)]),
        ]
        standings = calculate_standings(
            entries, players, rounds, total_rounds=3, bye_points=1.0
        )
        by_player = {standing.entry.player_id: standing for standing in standings}

        self.assertEqual(by_player["P0"].points, 1.0)
        # E1's final score 0.5, plus virtual rounds 2 and 3 at E0's own score of 1.
        self.assertEqual(by_player["P0"].buchholz, 2.5)
        self.assertEqual(by_player["P0"].buchholz_cut1, 2.0)
        # E1's opponents: E0 (actual score 1) and E2 twice (2.5 each).
        self.assertEqual(by_player["P1"].buchholz, 6.0)

    def test_wins_break_equal_standings_before_rating(self):
        players = make_players(2)
        entries = make_entries(2)
        entries[0].points = entries[1].points = 1.0
        entries[0].wins = 2
        entries[1].wins = 1

        standings = calculate_standings(entries, players)

        self.assertEqual(standings[0].entry.entry_id, entries[0].entry_id)


class TestEloRating(unittest.TestCase):
    def test_rating_difference_is_capped_at_400_in_both_directions(self):
        self.assertEqual(expected_score(1000, 2000), expected_score(1000, 1400))
        self.assertEqual(expected_score(2000, 1000), expected_score(2000, 1600))
        self.assertAlmostEqual(expected_score(1000, 1400), 1 / 11)

    def test_k_factor_rules(self):
        as_of = date(2026, 12, 7)
        few_games = make_players(1)[0]
        few_games.rated_games_count = 29
        self.assertEqual(k_factor(few_games, as_of), 40)

        young = make_players(1)[0]
        young.birth_date = date(2009, 12, 8)
        young.rated_games_count = 30
        self.assertEqual(k_factor(young, as_of), 40)

        historical_peak = make_players(1)[0]
        historical_peak.current_rating = 2350
        historical_peak.ever_reached_2400 = True
        self.assertEqual(k_factor(historical_peak, as_of), 10)

        historical_rating = make_players(1)[0]
        historical_rating.current_rating = 2350
        historical_rating.peak_rating = 2400
        self.assertEqual(k_factor(historical_rating, as_of), 10)

        currently_2400 = make_players(1)[0]
        currently_2400.current_rating = 2400
        self.assertEqual(k_factor(currently_2400, as_of), 10)

        established = make_players(1)[0]
        self.assertEqual(k_factor(established, as_of), 20)

    def test_event_delta_uses_half_up_rounding_once(self):
        self.assertEqual(round_rating_change(2.5), 3)
        self.assertEqual(round_rating_change(-2.5), -3)
        player = make_players(1)[0]
        with patch("modules.elo_rating.expected_score", return_value=0.975):
            self.assertEqual(
                calculate_event_rating_change(
                    player,
                    [RatedGame(1800, 1.0)],
                    as_of=date(2026, 12, 7),
                ),
                1,
            )

    def test_forfeit_games_are_excluded_from_rating_delta(self):
        player = make_players(1)[0]
        delta = calculate_event_rating_change(
            player,
            [RatedGame(1800, 1.0, counts_for_elo=False, is_forfeit=True)],
        )
        self.assertEqual(delta, 0)

    def test_provisional_rating_cutoffs_and_exact_threshold(self):
        five_games = [
            RatedGame(2000, 0.5),
            RatedGame(1800, 0.0),
            RatedGame(1900, 0.0),
            RatedGame(2100, 0.0),
            RatedGame(2200, 0.0),
        ]
        average = sum(game.opponent_rating for game in five_games) / 5
        self.assertEqual(calculate_provisional_rating(five_games), round(average - 320))
        self.assertIsNone(calculate_provisional_rating(five_games[:4]))
        self.assertIsNone(
            calculate_provisional_rating(
                [RatedGame(2000, 0.0) for _ in range(5)]
            )
        )

    def test_unrated_player_keeps_games_when_not_yet_provisionally_rated(self):
        player = Player(
            "P0", "New Player", "", date(2000, 1, 1), "IND",
            current_rating=None,
        )
        games = [RatedGame(1800, 0.0) for _ in range(4)]

        report = apply_event_rating(player, games)

        self.assertIsNone(report.new_rating)
        self.assertIsNone(player.current_rating)
        self.assertEqual(player.pending_unrated_games, games)
        self.assertEqual(player.rating_history, [])

        # The next event's game combines with the kept four to reach five.
        report = apply_event_rating(player, [RatedGame(1800, 1.0)])

        self.assertEqual(report.new_rating, 1800 + round(400 * (1 - 4) / 5))
        self.assertEqual(player.rated_games_count, 5)
        self.assertEqual(player.pending_unrated_games, [])
        self.assertEqual(player.rating_history, [report])

    def test_rating_history_keeps_every_event(self):
        player = make_players(1)[0]

        first = apply_event_rating(
            player, [RatedGame(1800, 1.0)], as_of=date(2026, 12, 7),
            tournament_id="T1",
        )
        second = apply_event_rating(
            player, [RatedGame(1800, 0.0)], tournament_id="T2"
        )

        self.assertEqual(player.rating_history, [first, second])
        self.assertEqual(
            (first.k_factor, first.actual_score_total,
             first.expected_score_total, first.change, first.tournament_id),
            (20, 1.0, 0.5, 10, "T1"),
        )
        self.assertEqual(second.tournament_id, "T2")
        self.assertEqual(first.previous_rating, 1800)
        self.assertEqual(second.previous_rating, first.new_rating)
        self.assertEqual(
            second.new_rating, second.previous_rating + second.change
        )

    def test_k_factor_past_2400_beats_fewer_than_30_games(self):
        player = make_players(1)[0]
        player.rated_games_count = 29
        player.current_rating = 2350
        player.peak_rating = 2400
        player.ever_reached_2400 = True
        self.assertEqual(k_factor(player, date(2026, 12, 7)), 10)

    def test_age_k_factor_uses_tournament_end_date(self):
        tournament = TournamentManager(None).create_tournament(
            "T1", "Event", 5, end_date=date(2027, 1, 5)
        )
        player = make_players(1, rating=2000)[0]
        player.birth_date = date(2009, 1, 1)

        report = apply_event_rating(
            player, [RatedGame(2000, 0.5)], as_of=tournament.end_date
        )

        # 18 on the event's end date, so the under-18 K=40 rule no longer applies.
        self.assertEqual(report.k_factor, 20)
        self.assertEqual(k_factor(player, date(2026, 12, 31)), 40)

    def test_round_game_adapter_preserves_forfeit_exclusion(self):
        players = make_players(3)
        entries = make_entries(3)
        round_ = make_round(
            1,
            [
                (entries[0], entries[1], "1-0", False),
                (entries[0], entries[2], "0-1", True),
            ],
        )

        games = rated_games_for_entry(entries[0], [round_], entries, players)

        self.assertEqual(len(games), 2)
        self.assertTrue(games[0].counts_for_elo)
        self.assertFalse(games[1].counts_for_elo)
        self.assertTrue(games[1].is_forfeit)


class TestReports(unittest.TestCase):
    def test_report_helpers_include_results_and_flags(self):
        players = make_players(2)
        entries = make_entries(2)
        pairing = Pairing(
            "BYE", 1, 1, entries[0].entry_id, None, pairing_type="BYE"
        )

        pairing_report = format_round_pairings([pairing], entries, players)
        standings = calculate_standings(entries, players)
        standings_report = format_standings(standings)
        rating_report = format_rating_report(
            [apply_event_rating(players[0], [RatedGame(1800, 1.0)])]
        )

        self.assertIn("BYE", pairing_report)
        self.assertIn("Buchholz Cut-1", standings_report)
        self.assertIn("Previous", rating_report)

    def test_standings_and_rating_reports_show_player_names(self):
        players = make_players(2)
        entries = make_entries(2)

        standings_report = format_standings(
            calculate_standings(entries, players), players
        )
        rating_report = format_rating_report(
            [apply_event_rating(players[0], [RatedGame(1800, 1.0)])], players
        )

        self.assertIn("Player 0", standings_report)
        self.assertIn("Player 1", standings_report)
        self.assertIn("Player 0 | 1800", rating_report)


if __name__ == "__main__":
    unittest.main()
