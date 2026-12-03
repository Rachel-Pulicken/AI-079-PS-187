import unittest
from copy import deepcopy
from datetime import date

from models.player import Player
from models.pairing import Pairing
from models.tournament_entry import TournamentEntry
from modules.initial_ranking import InitialRanking
from modules.pairing_engine import (
    PairingError,
    SwissPairingEngine,
    assign_colours,
    form_score_groups,
    generate_round_pairings,
    select_bye,
    split_s1_s2,
    validate_final_pairings,
    validate_no_rematches,
)
from modules.player_manager import PlayerManager


def make_entries(count, points=None):
    points = points or [0.0] * count
    return [
        TournamentEntry(
            entry_id=f"E{index}",
            player_id=f"P{index}",
            tournament_id="T1",
            points=points[index],
            initial_rank=index + 1,
        )
        for index in range(count)
    ]


def rank_player_entries(players, points=None):
    points = points or [0.0] * len(players)
    manager = PlayerManager()
    entries = []
    for index, player in enumerate(players):
        manager.register_player(player)
        entries.append(
            TournamentEntry(
                entry_id=f"E-{player.player_id}",
                player_id=player.player_id,
                tournament_id="T1",
                points=points[index],
            )
        )
    return InitialRanking(manager).rank_entries(entries)


class TestScoreGroupsAndSplitting(unittest.TestCase):
    def test_score_groups_descending_and_preserve_rank(self):
        entries = make_entries(5, [1.0, 0.5, 1.0, 0.5, 1.0])
        entries[0].initial_rank = 3
        entries[2].initial_rank = 1
        entries[4].initial_rank = 2

        groups = form_score_groups(entries)

        self.assertEqual(
            [[entry.entry_id for entry in group] for group in groups],
            [["E2", "E4", "E0"], ["E1", "E3"]],
        )

    def test_withdrawn_entries_are_excluded(self):
        entries = make_entries(3)
        entries[1].withdrawn = True

        self.assertEqual(
            [[entry.entry_id for entry in group] for group in form_score_groups(entries)],
            [["E0", "E2"]],
        )

    def test_s1_and_s2_split_even_and_odd_groups(self):
        entries = make_entries(5)

        s1, s2 = split_s1_s2(entries[:4])
        self.assertEqual([entry.entry_id for entry in s1], ["E0", "E1"])
        self.assertEqual([entry.entry_id for entry in s2], ["E2", "E3"])

        s1, s2 = split_s1_s2(entries)
        self.assertEqual([entry.entry_id for entry in s1], ["E0", "E1", "E2"])
        self.assertEqual([entry.entry_id for entry in s2], ["E3", "E4"])


class TestColours(unittest.TestCase):
    def test_alternation_and_colour_due_are_respected(self):
        first, second = make_entries(2)
        first.colour_history = ["WHITE"]
        second.colour_history = ["BLACK"]

        self.assertEqual(assign_colours(first, second), ("E1", "E0"))

    def test_higher_ranked_player_gets_common_due_colour(self):
        first, second = make_entries(2)
        first.colour_history = ["BLACK"]
        second.colour_history = ["BLACK"]

        self.assertEqual(assign_colours(first, second), ("E0", "E1"))

    def test_difference_boundary_of_two_is_legal(self):
        first, second = make_entries(2)
        first.colour_history = ["WHITE", "WHITE", "BLACK", "WHITE", "BLACK"]
        second.colour_history = ["WHITE"]

        pairings = generate_round_pairings([first, second], 5)

        self.assertEqual(
            (pairings[0].white_entry_id, pairings[0].black_entry_id),
            ("E0", "E1"),
        )
        self.assertEqual(
            first.colour_history.count("WHITE")
            - first.colour_history.count("BLACK"),
            2,
        )

    def test_colour_balance_plus_two_cannot_become_plus_three(self):
        first, second = make_entries(2)
        first.colour_history = ["WHITE", "WHITE", "BLACK", "WHITE"]
        self.assertEqual(
            first.colour_history.count("WHITE")
            - first.colour_history.count("BLACK"),
            2,
        )

        white_entry_id, black_entry_id = assign_colours(first, second)

        self.assertEqual(black_entry_id, first.entry_id)
        self.assertNotEqual(white_entry_id, first.entry_id)
        resulting_balance = (
            first.colour_history.count("WHITE")
            - first.colour_history.count("BLACK")
            - 1
        )
        self.assertEqual(resulting_balance, 1)

    def test_colour_balance_minus_two_cannot_become_minus_three(self):
        first, second = make_entries(2)
        first.colour_history = ["BLACK", "BLACK", "WHITE", "BLACK"]
        self.assertEqual(
            first.colour_history.count("WHITE")
            - first.colour_history.count("BLACK"),
            -2,
        )

        white_entry_id, black_entry_id = assign_colours(first, second)

        self.assertEqual(white_entry_id, first.entry_id)
        self.assertNotEqual(black_entry_id, first.entry_id)
        resulting_balance = (
            first.colour_history.count("WHITE")
            - first.colour_history.count("BLACK")
            + 1
        )
        self.assertEqual(resulting_balance, -1)

    def test_three_consecutive_colours_are_rejected(self):
        first, second = make_entries(2)
        first.colour_history = ["WHITE", "WHITE"]
        second.colour_history = ["BLACK"]
        pairing = Pairing("PAIR", 1, 1, "E0", "E1")

        with self.assertRaises(PairingError):
            validate_final_pairings([pairing], [first, second], 1)

    def test_colours_can_force_backtracking_to_alternative_pairing(self):
        entries = make_entries(4)
        entries[0].colour_history = ["WHITE", "BLACK", "WHITE", "BLACK", "WHITE", "WHITE"]
        entries[1].colour_history = ["BLACK", "WHITE", "BLACK", "WHITE", "BLACK", "BLACK"]
        entries[2].colour_history = ["WHITE", "BLACK", "WHITE", "BLACK", "WHITE", "WHITE"]
        entries[3].colour_history = ["BLACK", "WHITE", "BLACK", "WHITE", "BLACK", "BLACK"]

        pairings = generate_round_pairings(entries, 1)

        self.assertEqual(
            {
                frozenset((pairing.white_entry_id, pairing.black_entry_id))
                for pairing in pairings
            },
            {frozenset(("E0", "E3")), frozenset(("E1", "E2"))},
        )


class TestByeAndFloaterRules(unittest.TestCase):
    def test_bye_goes_to_lowest_ranked_eligible_in_lowest_group(self):
        entries = make_entries(5, [1.0, 0.5, 0.5, 0.0, 0.0])
        entries[4].has_received_bye = True

        self.assertEqual(select_bye(entries).entry_id, "E3")

    def test_bye_is_awarded_and_recorded_once(self):
        entries = make_entries(3)

        pairings = generate_round_pairings(entries, 1)

        bye = next(pairing for pairing in pairings if pairing.is_bye)
        entry = next(entry for entry in entries if entry.entry_id == bye.white_entry_id)
        self.assertEqual(entry.points, 1.0)
        self.assertTrue(entry.has_received_bye)
        next_bye = select_bye(entries)
        self.assertNotEqual(next_bye.entry_id, entry.entry_id)

    def test_bye_falls_back_to_an_eligible_higher_score_group(self):
        entries = make_entries(3, [1.0, 0.0, 0.0])
        entries[1].has_received_bye = True
        entries[2].has_received_bye = True

        self.assertEqual(select_bye(entries).entry_id, "E0")

    def test_bye_fallback_chooses_lowest_ranked_entry_in_next_group(self):
        entries = make_entries(5, [1.0, 0.5, 0.5, 0.0, 0.0])
        entries[3].has_received_bye = True
        entries[4].has_received_bye = True

        self.assertEqual(select_bye(entries).entry_id, "E2")

    def test_round_generation_uses_bye_fallback_and_awards_points_once(self):
        bye_points = 0.5
        entries = make_entries(5, [1.0, 0.5, 0.5, 0.0, 0.0])
        entries[3].has_received_bye = True
        entries[4].has_received_bye = True
        self.assertEqual(
            [[entry.entry_id for entry in group] for group in form_score_groups(entries)],
            [["E0"], ["E1", "E2"], ["E3", "E4"]],
        )
        previous_points = {
            entry.entry_id: entry.points for entry in entries
        }
        previous_histories = deepcopy(entries)

        pairings = generate_round_pairings(
            entries,
            round_number=1,
            bye_points=bye_points,
        )

        bye_pairings = [pairing for pairing in pairings if pairing.is_bye]
        self.assertEqual(len(bye_pairings), 1)
        self.assertEqual(bye_pairings[0].white_entry_id, "E2")
        self.assertTrue(entries[2].has_received_bye)
        self.assertEqual(entries[2].points, previous_points["E2"] + bye_points)
        for entry in entries:
            if entry.entry_id != "E2":
                self.assertEqual(entry.points, previous_points[entry.entry_id])
        self.assertTrue(entries[3].has_received_bye)
        self.assertTrue(entries[4].has_received_bye)
        self.assertNotEqual(select_bye(entries).entry_id, "E2")
        self.assertNotIn(
            entries[3].entry_id,
            [pairing.white_entry_id for pairing in bye_pairings],
        )
        self.assertNotIn(
            entries[4].entry_id,
            [pairing.white_entry_id for pairing in bye_pairings],
        )
        self.assertEqual(
            {
                frozenset((pairing.white_entry_id, pairing.black_entry_id))
                for pairing in pairings
                if not pairing.is_bye
            },
            {frozenset(("E0", "E1")), frozenset(("E3", "E4"))},
        )
        validate_no_rematches(pairings, previous_histories)

    def test_bye_selection_errors_only_when_every_group_is_exhausted(self):
        entries = make_entries(5, [1.0, 0.5, 0.5, 0.0, 0.0])
        for entry in entries:
            entry.has_received_bye = True

        with self.assertRaisesRegex(PairingError, "every active player"):
            select_bye(entries)

    def test_multiple_odd_score_groups_cascade_floaters(self):
        entries = make_entries(
            10,
            [2.0, 2.0, 2.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0],
        )
        expected_score_groups = [
            ["E0", "E1", "E2"],
            ["E3", "E4", "E5"],
            ["E6", "E7", "E8", "E9"],
        ]
        self.assertEqual(
            [[entry.entry_id for entry in group] for group in form_score_groups(entries)],
            expected_score_groups,
        )

        first_round_pairings = generate_round_pairings(entries, 1)
        previous_entries = deepcopy(entries)
        first_round_floaters = [
            entry for entry in entries if entry.float_history[-1] == "1:DOWN"
        ]
        self.assertEqual([entry.entry_id for entry in first_round_floaters], ["E2"])
        self.assertEqual(first_round_floaters[0].points, 2.0)
        self.assertEqual(first_round_floaters[0].opponents[-1], "P3")
        self.assertEqual(
            {
                frozenset((pairing.white_entry_id, pairing.black_entry_id))
                for pairing in first_round_pairings
            },
            {
                frozenset(("E0", "E1")),
                frozenset(("E2", "E3")),
                frozenset(("E4", "E5")),
                frozenset(("E6", "E8")),
                frozenset(("E7", "E9")),
            },
        )

        # Round two is checked against the fresh snapshot containing round-one
        # opponents and floater history.
        pairings = generate_round_pairings(entries, 2)

        self.assertEqual(len(pairings), 5)
        self.assertEqual(
            [[entry.entry_id for entry in group] for group in form_score_groups(entries)],
            expected_score_groups,
        )
        floaters = [
            entry for entry in entries if entry.float_history[-1] == "2:DOWN"
        ]
        self.assertEqual([entry.entry_id for entry in floaters], ["E1"])
        self.assertEqual(floaters[0].points, 2.0)
        self.assertEqual(floaters[0].opponents[-1], "P4")
        self.assertEqual(
            [entry.float_history[-1] for entry in entries],
            [
                "2:NONE", "2:DOWN", "2:NONE", "2:NONE", "2:NONE",
                "2:NONE", "2:NONE", "2:NONE", "2:NONE", "2:NONE",
            ],
        )
        self.assertTrue(
            all(
                not (
                    previous_entries[index].float_history[-1].endswith("DOWN")
                    and entry.float_history[-1].endswith("DOWN")
                )
                for index, entry in enumerate(entries)
            )
        )

        expected_pairings = [
            ("E2", "E0"),
            ("E4", "E1"),
            ("E5", "E3"),
            ("E9", "E6"),
            ("E8", "E7"),
        ]
        self.assertEqual(
            {
                frozenset((pairing.white_entry_id, pairing.black_entry_id))
                for pairing in pairings
            },
            {frozenset(pair) for pair in expected_pairings},
        )
        self.assertEqual(
            [pairing.board_number for pairing in pairings],
            [1, 2, 3, 4, 5],
        )

        # The downfloater joins the middle group. Its merged S1={E1,E3} and
        # S2={E4,E5}; the other groups are E0/E2 and E6/E7 against E8/E9.
        cross_half_groups = [
            ({"E0"}, {"E2"}),
            ({"E1", "E3"}, {"E4", "E5"}),
            ({"E6", "E7"}, {"E8", "E9"}),
        ]
        for pairing in pairings:
            white = pairing.white_entry_id
            black = pairing.black_entry_id
            self.assertTrue(
                any(
                    (white in s1 and black in s2)
                    or (white in s2 and black in s1)
                    for s1, s2 in cross_half_groups
                ),
                f"{white} vs {black} does not cross its assigned S1/S2 halves",
            )
        validate_no_rematches(pairings, previous_entries)

    def test_downfloater_pairs_with_highest_ranked_legal_opponent(self):
        entries = make_entries(4, [1.0, 0.0, 0.0, 0.0])

        pairings = generate_round_pairings(entries, 1)

        self.assertEqual(
            [
                frozenset((pairing.white_entry_id, pairing.black_entry_id))
                for pairing in pairings
            ],
            [frozenset(("E0", "E1")), frozenset(("E2", "E3"))],
        )
        self.assertEqual(entries[0].float_history[-1], "1:DOWN")

    def test_previous_downfloater_is_replaced_by_an_alternative_legal_floater(self):
        entries = make_entries(6, [1.0, 1.0, 1.0, 0.0, 0.0, 0.0])

        first_round = generate_round_pairings(entries, 1)
        self.assertEqual(entries[2].float_history[-1], "1:DOWN")
        first_round_pairing = next(
            pairing for pairing in first_round
            if entries[2].entry_id
            in (pairing.white_entry_id, pairing.black_entry_id)
        )
        first_round_opponent_id = (
            first_round_pairing.black_entry_id
            if first_round_pairing.white_entry_id == entries[2].entry_id
            else first_round_pairing.white_entry_id
        )
        self.assertEqual(
            entries[2].opponents[-1],
            next(
                entry.player_id for entry in entries
                if entry.entry_id == first_round_opponent_id
            ),
        )

        # These are the updated standings after round one: the same three
        # players form the top score group, so E2 would otherwise be eligible
        # again but its previous-round DOWN history forbids that.
        for entry in entries[:3]:
            entry.points = 1.0
        for entry in entries[3:]:
            entry.points = 0.0
        self.assertEqual(
            [[entry.entry_id for entry in group] for group in form_score_groups(entries)],
            [
                ["E0", "E1", "E2"],
                ["E3", "E4", "E5"],
            ],
        )
        previous_round_entries = deepcopy(entries)
        pairings = generate_round_pairings(entries, 2)

        self.assertEqual(entries[2].float_history[-2:], ["1:DOWN", "2:NONE"])
        self.assertEqual(entries[1].float_history[-1], "2:DOWN")
        self.assertNotEqual(entries[1].float_history[-2], "1:DOWN")
        self.assertEqual(entries[1].opponents[-1], "P4")
        self.assertEqual(
            [
                frozenset((pairing.white_entry_id, pairing.black_entry_id))
                for pairing in pairings
            ],
            [
                frozenset(("E0", "E2")),
                frozenset(("E1", "E4")),
                frozenset(("E3", "E5")),
            ],
        )
        round_two_cross_half_groups = [
            ({"E0"}, {"E2"}),
            ({"E1", "E3"}, {"E4", "E5"}),
        ]
        for pairing in pairings:
            white = pairing.white_entry_id
            black = pairing.black_entry_id
            self.assertTrue(
                any(
                    (white in s1 and black in s2)
                    or (white in s2 and black in s1)
                    for s1, s2 in round_two_cross_half_groups
                ),
                f"{white} vs {black} does not cross its assigned S1/S2 halves",
            )
        self.assertEqual(
            [entry.entry_id for entry in entries if entry.float_history[-1] == "2:DOWN"],
            ["E1"],
        )
        self.assertEqual(
            [pairing.board_number for pairing in pairings],
            [1, 2, 3],
        )
        validate_no_rematches(pairings, previous_round_entries)


class TestRematchesAndValidation(unittest.TestCase):
    def test_natural_pairing_uses_alternative_s2_exchange(self):
        from copy import deepcopy

        entries = make_entries(4)
        entries[0].opponents = ["P2"]
        entries[1].opponents = ["P0"]
        previous_entries = deepcopy(entries)

        pairings = generate_round_pairings(entries, 1)

        self.assertEqual(
            {(pairing.white_entry_id, pairing.black_entry_id) for pairing in pairings},
            {("E0", "E3"), ("E1", "E2")},
        )
        validate_no_rematches(pairings, previous_entries)

    def test_no_same_half_fallback_when_all_cross_half_pairs_are_rematches(self):
        entries = make_entries(4)
        entries[0].opponents = ["P2", "P3"]
        entries[1].opponents = ["P2", "P3"]
        entries[2].opponents = ["P0", "P1"]
        entries[3].opponents = ["P0", "P1"]

        with self.assertRaisesRegex(PairingError, "No legal pairing"):
            generate_round_pairings(entries, 1)

    def test_lexicographically_smallest_complete_s2_exchange_is_selected(self):
        entries = make_entries(6)
        entries[0].opponents = ["P3"]
        entries[1].opponents = ["P3", "P5"]

        pairings = generate_round_pairings(entries, 1)

        self.assertEqual(
            [
                frozenset((pairing.white_entry_id, pairing.black_entry_id))
                for pairing in pairings
            ],
            [
                frozenset(("E0", "E5")),
                frozenset(("E1", "E4")),
                frozenset(("E2", "E3")),
            ],
        )

    def test_no_legal_pairing_when_every_next_group_player_is_met(self):
        entries = make_entries(3, [1.0, 0.0, 0.0])
        entries[0].opponents = ["P1", "P2"]
        entries[1].opponents = ["P0"]
        entries[2].opponents = ["P0"]

        with self.assertRaisesRegex(PairingError, "could not be paired"):
            generate_round_pairings(entries, 1)

    def test_validation_rejects_repeated_opponents(self):
        entries = make_entries(2)
        entries[0].opponents = ["P1"]
        pairing = Pairing("PAIR", 1, 1, "E0", "E1")

        with self.assertRaisesRegex(PairingError, "Rematch"):
            validate_no_rematches([pairing], entries)

    def test_validation_rejects_missing_entry_and_incorrect_boards(self):
        entries = make_entries(4)
        pairings = [
            Pairing("PAIR1", 1, 1, "E0", "E1"),
            Pairing("PAIR2", 1, 3, "E2", "E3"),
        ]

        with self.assertRaisesRegex(PairingError, "sequential"):
            validate_final_pairings(pairings, entries, 1)

    def test_withdrawal_after_round_three_creates_even_round_four(self):
        entries = make_entries(5)
        for round_number in (1, 2, 3):
            generate_round_pairings(entries, round_number)

        withdrawn_entry = entries[0]
        withdrawn_entry.withdrawn = True
        withdrawn_entry.withdrawal_round = 4
        previous_entries = deepcopy(entries)

        pairings = generate_round_pairings(entries, 4)

        active_entries = [entry for entry in entries if not entry.withdrawn]
        paired_entry_ids = [
            entry_id
            for pairing in pairings
            for entry_id in (pairing.white_entry_id, pairing.black_entry_id)
            if entry_id is not None
        ]
        self.assertNotIn(withdrawn_entry.entry_id, paired_entry_ids)
        self.assertCountEqual(
            paired_entry_ids,
            [entry.entry_id for entry in active_entries],
        )
        self.assertEqual(
            sum(pairing.is_bye for pairing in pairings),
            len(active_entries) % 2,
        )
        self.assertEqual(
            [pairing.board_number for pairing in pairings],
            list(range(1, len(pairings) + 1)),
        )
        validate_no_rematches(pairings, previous_entries)


class TestPairingRatingAndIntegrationEdges(unittest.TestCase):
    def test_unrated_player_score_and_five_games_do_not_change_pairing(self):
        unrated = Player(
            "P0", "Unrated", "", date(2000, 1, 1), "IND",
            current_rating=None, rated_games_count=5,
        )
        rated = Player(
            "P1", "Rated", "", date(2000, 1, 1), "IND",
            current_rating=1800,
        )
        self.assertEqual(unrated.pairing_rating, 1000)
        entries = rank_player_entries([unrated, rated], [0.5, 0.5])

        pairings = generate_round_pairings(entries, 1)

        self.assertEqual(len(pairings), 1)
        self.assertEqual(
            {entry.player_id for entry in entries},
            {unrated.player_id, rated.player_id},
        )
        self.assertEqual(
            {entry.player_id: entry.initial_rank for entry in entries},
            {"P1": 1, "P0": 2},
        )

    def test_rating_gap_is_not_used_as_pairing_constraint(self):
        high = Player("P0", "High", "GM", date(1980, 1, 1), "IND", 2400)
        low = Player("P1", "Low", "", date(1980, 1, 1), "IND", 1700)
        entries = rank_player_entries([high, low], [0.0, 0.0])

        self.assertGreater(high.current_rating - low.current_rating, 400)
        self.assertEqual(len(generate_round_pairings(entries, 1)), 1)

    def test_historical_peak_does_not_replace_current_rating_for_initial_rank(self):
        player = Player(
            "P0", "Former 2400", "GM", date(1980, 1, 1), "IND",
            current_rating=2350, peak_rating=2400, ever_reached_2400=True,
        )
        higher_current = Player(
            "P1", "Current 2360", "", date(1980, 1, 1), "IND",
            current_rating=2360,
        )
        entries = rank_player_entries([player, higher_current], [0.0, 0.0])

        pairings = generate_round_pairings(entries, 1)

        self.assertEqual(player.current_rating, 2350)
        self.assertTrue(player.ever_reached_2400)
        self.assertEqual(entries[0].player_id, "P1")
        self.assertEqual(pairings[0].white_entry_id, "E-P1")

    def test_generated_pairings_record_history_and_number_boards(self):
        entries = make_entries(4)

        pairings = generate_round_pairings(entries, 2)

        self.assertEqual([pairing.board_number for pairing in pairings], [1, 2])
        self.assertEqual(
            [
                (pairing.white_entry_id, pairing.black_entry_id)
                for pairing in pairings
            ],
            [("E0", "E2"), ("E1", "E3")],
        )
        self.assertTrue(all(entry.opponents for entry in entries))
        self.assertTrue(all(entry.colour_history for entry in entries))
        self.assertTrue(all(entry.float_history[-1] == "2:NONE" for entry in entries))

    def test_next_round_uses_recorded_history_to_avoid_rematches(self):
        entries = make_entries(4)

        first_round = generate_round_pairings(entries, 1)
        second_round = generate_round_pairings(entries, 2)
        first_opponents = {
            frozenset((pairing.white_entry_id, pairing.black_entry_id))
            for pairing in first_round
        }
        second_opponents = {
            frozenset((pairing.white_entry_id, pairing.black_entry_id))
            for pairing in second_round
        }

        self.assertTrue(first_opponents.isdisjoint(second_opponents))

    def test_custom_bye_value_is_applied(self):
        entries = make_entries(3)

        pairings = SwissPairingEngine(bye_points=0.5).generate_round_pairings(
            entries, 1
        )

        bye = next(pairing for pairing in pairings if pairing.is_bye)
        entry = next(entry for entry in entries if entry.entry_id == bye.white_entry_id)
        self.assertEqual(entry.points, 0.5)

    def test_failed_odd_field_pairing_does_not_mutate_bye_or_histories(self):
        entries = make_entries(5)
        for first in range(4):
            entries[first].opponents = [
                entries[second].player_id
                for second in range(4)
                if second != first
            ]
        before = {
            entry.entry_id: (
                entry.points,
                entry.has_received_bye,
                list(entry.opponents),
                list(entry.colour_history),
                list(entry.float_history),
            )
            for entry in entries
        }

        with self.assertRaises(PairingError):
            generate_round_pairings(entries, 1)

        after = {
            entry.entry_id: (
                entry.points,
                entry.has_received_bye,
                list(entry.opponents),
                list(entry.colour_history),
                list(entry.float_history),
            )
            for entry in entries
        }
        self.assertEqual(after, before)

    def test_unavailable_bye_does_not_mutate_points_or_histories(self):
        entries = make_entries(3, [1.0, 0.0, 0.0])
        for entry in entries:
            entry.has_received_bye = True
        before = [
            (entry.points, list(entry.opponents), list(entry.colour_history),
             list(entry.float_history))
            for entry in entries
        ]

        with self.assertRaisesRegex(PairingError, "every active player"):
            generate_round_pairings(entries, 2)

        self.assertEqual(
            [
                (entry.points, entry.opponents, entry.colour_history,
                 entry.float_history)
                for entry in entries
            ],
            before,
        )


if __name__ == "__main__":
    unittest.main()
