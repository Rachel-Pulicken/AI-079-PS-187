"""End-to-end tournament workflow: setup -> pairing -> results -> standings -> ratings."""

from datetime import date

from models.game import Game
from models.player import Player
from models.round import Round
from modules.elo_rating import apply_event_rating, rated_games_for_entry
from modules.initial_ranking import InitialRanking
from modules.pairing_engine import SwissPairingEngine
from modules.player_manager import PlayerManager
from modules.reports import format_rating_report, format_round_pairings, format_standings
from modules.result_manager import ResultManager
from modules.standings import calculate_standings
from modules.tournament_manager import TournamentManager


def demo_result(white: Player, black: Player) -> str:
    """Stand-in for real results: the higher pairing rating wins, equal draws."""
    if white.pairing_rating == black.pairing_rating:
        return "1/2-1/2"
    return "1-0" if white.pairing_rating > black.pairing_rating else "0-1"


def run_tournament(players: list[Player], tournament_id: str, total_rounds: int) -> None:
    # Phase 1: register players, create the tournament and rank entries.
    player_manager = PlayerManager()
    for player in players:
        player_manager.register_player(player)
    tournament_manager = TournamentManager(player_manager)
    tournament = tournament_manager.create_tournament(
        tournament_id, "Demo Swiss", total_rounds, bye_points=1.0,
        end_date=date(2026, 12, 3),
    )
    for player in players:
        tournament_manager.add_player_to_tournament(tournament_id, player.player_id)
    entries = InitialRanking(player_manager).rank_entries(
        tournament_manager.get_tournament_players(tournament_id)
    )
    tournament_manager.start_tournament(tournament_id)

    entry_lookup = {entry.entry_id: entry for entry in entries}
    engine = SwissPairingEngine(tournament.bye_points)
    results = ResultManager()
    rounds: list[Round] = []

    for round_number in range(1, total_rounds + 1):
        # Phase 2: the pairing engine pairs the round and awards any bye points.
        round_ = Round(round_number, engine.generate_round_pairings(entries, round_number))
        tournament.current_round = round_number
        print(f"\nRound {round_number}\n" + format_round_pairings(round_.pairings, entries, players))

        # Phase 3: record every result on the round's game records.
        for pairing in round_.pairings:
            if pairing.is_bye:
                results.record_result(pairing, None, entries, "BYE")
                continue
            game = Game(f"G-{pairing.pairing_id}", pairing.pairing_id)
            round_.games.append(game)
            white = player_manager.get_player(entry_lookup[pairing.white_entry_id].player_id)
            black = player_manager.get_player(entry_lookup[pairing.black_entry_id].player_id)
            results.record_result(pairing, game, entries, demo_result(white, black))
        round_.status = "COMPLETED"
        rounds.append(round_)

    standings = calculate_standings(
        entries, player_manager, rounds,
        total_rounds=total_rounds, bye_points=tournament.bye_points,
    )
    print("\nFinal standings\n" + format_standings(standings, players))

    # Collect every player's games before applying any change, so opponents' pre-event ratings are used.
    all_players = player_manager.get_all_players()
    event_games = {
        entry.player_id: rated_games_for_entry(entry, rounds, entries, all_players)
        for entry in entries
    }
    changes = [
        apply_event_rating(
            player_manager.get_player(player_id), games,
            as_of=tournament.end_date, tournament_id=tournament.tournament_id,
        )
        for player_id, games in event_games.items()
    ]
    print("\nRating changes\n" + format_rating_report(changes, players))
    tournament_manager.complete_tournament(tournament_id)


if __name__ == "__main__":
    run_tournament(
        [
            Player("P1", "Asha", "GM", date(1990, 3, 1), "IND", 2450, rated_games_count=200),
            Player("P2", "Ben", "IM", date(1995, 6, 9), "ENG", 2300, rated_games_count=120),
            Player("P3", "Chen", "", date(2001, 1, 15), "CHN", 1950, rated_games_count=45),
            Player("P4", "Dina", "", date(2008, 11, 2), "IND", 1700, rated_games_count=12),
            Player("P5", "Eli", "", date(1999, 7, 21), "USA"),
        ],
        tournament_id="T1",
        total_rounds=3,
    )
