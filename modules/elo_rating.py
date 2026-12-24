"""FIDE-style event rating calculations and provisional ratings."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from models.round import Round
from models.player import Player
from models.tournament_entry import TournamentEntry
from modules.result_manager import normalise_result


@dataclass(frozen=True)
class RatedGame:
    opponent_rating: int
    actual_score: float
    counts_for_elo: bool = True
    is_forfeit: bool = False


@dataclass(frozen=True)
class RatingChange:
    player_id: str
    previous_rating: int | None
    new_rating: int | None
    change: int | None
    provisional: bool = False


def expected_score(player_rating: int, opponent_rating: int) -> float:
    """Calculate expected score with a maximum rating difference of 400."""
    difference = max(-400, min(400, opponent_rating - player_rating))
    return 1.0 / (1.0 + 10 ** (difference / 400.0))


def _age_on(player: Player, as_of: date) -> int:
    age = as_of.year - player.birth_date.year
    if (as_of.month, as_of.day) < (player.birth_date.month, player.birth_date.day):
        age -= 1
    return age


def k_factor(player: Player, as_of: date | None = None) -> int:
    """Return the player's event K-factor using their current rating state."""
    rating = player.current_rating
    if rating is None:
        raise ValueError("An unrated player does not have an event K-factor")
    # The under-30-games rule takes priority, even over a past 2400 rating.
    if player.rated_games_count < 30:
        return 40
    if _age_on(player, as_of or date.today()) < 18 and rating < 2300:
        return 40
    if (
        player.ever_reached_2400
        or (player.peak_rating is not None and player.peak_rating >= 2400)
        or rating >= 2400
    ):
        return 10
    return 20


def round_rating_change(delta: float) -> int:
    """Round once to an integer, with exact halves away from zero."""
    return int(Decimal(str(delta)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def calculate_event_rating_change(
    player: Player,
    games: Iterable[RatedGame],
    *,
    as_of: date | None = None,
) -> int:
    """Calculate one rounded rating delta for all eligible games in an event."""
    if player.current_rating is None:
        raise ValueError("Cannot calculate a rated-event change for an unrated player")
    total = 0.0
    for game in games:
        if not game.counts_for_elo or game.is_forfeit:
            continue
        if game.actual_score not in (0.0, 0.5, 1.0):
            raise ValueError(f"Invalid actual score: {game.actual_score!r}")
        total += game.actual_score - expected_score(
            player.current_rating, game.opponent_rating
        )
    return round_rating_change(k_factor(player, as_of) * total)


def calculate_provisional_rating(
    games: Iterable[RatedGame],
) -> int | None:
    """Calculate an unrated player's provisional rating when eligible."""
    qualifying = [
        game
        for game in games
        if game.counts_for_elo and not game.is_forfeit
    ]
    if any(game.actual_score not in (0.0, 0.5, 1.0) for game in qualifying):
        raise ValueError("Actual scores must be 0, 0.5, or 1")
    if len(qualifying) < 5 or sum(game.actual_score for game in qualifying) < 0.5:
        return None
    average_opponent_rating = sum(
        game.opponent_rating for game in qualifying
    ) / len(qualifying)
    wins = sum(game.actual_score == 1.0 for game in qualifying)
    losses = sum(game.actual_score == 0.0 for game in qualifying)
    rating = average_opponent_rating + 400 * (
        wins - losses
    ) / len(qualifying)
    return round_rating_change(rating)


def rated_games_for_entry(
    entry: TournamentEntry,
    rounds: Iterable[Round],
    entries: Iterable[TournamentEntry] | Mapping[str, TournamentEntry],
    players: Iterable[Player] | Mapping[str, Player],
) -> list[RatedGame]:
    """Build this player's rating inputs from completed round game records."""
    entry_lookup = (
        {item.entry_id: item for item in entries.values()}
        if isinstance(entries, Mapping)
        else {item.entry_id: item for item in entries}
    )
    player_lookup = (
        dict(players)
        if isinstance(players, Mapping)
        else {player.player_id: player for player in players}
    )
    rated_games: list[RatedGame] = []
    for round_ in rounds:
        games_by_pairing = {game.pairing_id: game for game in round_.games}
        for pairing in round_.pairings:
            if pairing.is_bye:
                continue
            game = games_by_pairing.get(pairing.pairing_id)
            if game is None or game.result is None:
                continue
            if entry.entry_id == pairing.white_entry_id:
                opponent_entry_id = pairing.black_entry_id
                own_score_position = 1
            elif entry.entry_id == pairing.black_entry_id:
                opponent_entry_id = pairing.white_entry_id
                own_score_position = 2
            else:
                continue
            if opponent_entry_id is None:
                raise ValueError("A non-bye pairing must have a black entry")
            opponent_entry = entry_lookup.get(opponent_entry_id)
            if opponent_entry is None:
                raise ValueError(f"Unknown opponent entry {opponent_entry_id!r}")
            opponent = player_lookup.get(opponent_entry.player_id)
            if opponent is None:
                raise ValueError(f"Unknown player {opponent_entry.player_id!r}")
            if opponent.current_rating is None:
                continue
            _, white_score, black_score, result_forfeit = normalise_result(
                game.result
            )
            rated_games.append(
                RatedGame(
                    opponent_rating=opponent.current_rating,
                    actual_score=(
                        white_score if own_score_position == 1 else black_score
                    ),
                    counts_for_elo=game.counts_for_elo and not result_forfeit,
                    is_forfeit=game.is_forfeit or result_forfeit,
                )
            )
    return rated_games


def apply_event_rating(
    player: Player,
    games: Iterable[RatedGame],
    *,
    as_of: date | None = None,
) -> RatingChange:
    """Apply a rated-event delta or create a provisional rating if eligible."""
    game_list = [
        game for game in games if game.counts_for_elo and not game.is_forfeit
    ]
    previous = player.current_rating
    if previous is None:
        game_list = player.pending_unrated_games + game_list
        provisional = calculate_provisional_rating(game_list)
        if provisional is None:
            player.pending_unrated_games = game_list
            return RatingChange(player.player_id, None, None, None, True)
        player.pending_unrated_games = []
        player.current_rating = provisional
        player.rated_games_count += len(game_list)
        _update_peak(player)
        report = RatingChange(player.player_id, None, provisional, None, True)
        player.rating_history.append(report)
        return report

    change = calculate_event_rating_change(player, game_list, as_of=as_of)
    player.current_rating = previous + change
    player.rated_games_count += len(game_list)
    _update_peak(player)
    report = RatingChange(player.player_id, previous, player.current_rating, change)
    player.rating_history.append(report)
    return report


def _update_peak(player: Player) -> None:
    if player.current_rating is None:
        return
    if player.peak_rating is None or player.current_rating > player.peak_rating:
        player.peak_rating = player.current_rating
    if player.current_rating >= 2400:
        player.ever_reached_2400 = True
