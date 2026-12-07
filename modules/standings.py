"""Tournament standings and Swiss tie-break calculations."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from models.player import Player
from models.round import Round
from models.tournament_entry import TournamentEntry
from modules.result_manager import normalise_result


@runtime_checkable
class _PlayerProvider(Protocol):
    def get_all_players(self) -> list[Player]:
        ...


@dataclass(frozen=True)
class Standing:
    rank: int
    entry: TournamentEntry
    points: float
    buchholz_cut1: float
    buchholz: float
    sonneborn_berger: float
    wins: int
    rating: int


def _player_lookup(
    players: Iterable[Player] | Mapping[str, Player] | _PlayerProvider,
) -> dict[str, Player]:
    if isinstance(players, Mapping):
        return dict(players)
    if isinstance(players, _PlayerProvider):
        return {player.player_id: player for player in players.get_all_players()}
    return {player.player_id: player for player in players}


def calculate_standings(
    entries: Iterable[TournamentEntry],
    players: Iterable[Player] | Mapping[str, Player] | _PlayerProvider,
    rounds: Iterable[Round] = (),
    *,
    total_rounds: int | None = None,
    bye_points: float = 1.0,
) -> list[Standing]:
    """Calculate final scores and tie-breaks from recorded rounds."""
    entry_list = list(entries)
    entry_by_id = {entry.entry_id: entry for entry in entry_list}
    player_by_id = _player_lookup(players)
    round_list = list(rounds)
    if any(round_.round_number < 1 for round_ in round_list):
        raise ValueError("Round numbers must be at least one")
    round_by_number = {round_.round_number: round_ for round_ in round_list}
    if len(round_by_number) != len(round_list):
        raise ValueError("Round numbers must be unique")
    if total_rounds is None:
        total_rounds = max(round_by_number, default=0)
    if total_rounds < 0:
        raise ValueError("Total rounds cannot be negative")
    if round_by_number and max(round_by_number) > total_rounds:
        raise ValueError("Total rounds cannot be less than a recorded round")
    if bye_points < 0:
        raise ValueError("Bye points cannot be negative")

    scores = {entry.entry_id: 0.0 for entry in entry_list}
    opponent_ids: dict[str, list[str]] = {entry.entry_id: [] for entry in entry_list}
    virtual_scores: dict[str, list[float]] = {
        entry.entry_id: [] for entry in entry_list
    }
    sb_contributions: dict[str, list[tuple[str, float]]] = {
        entry.entry_id: [] for entry in entry_list
    }
    score_after_round: dict[tuple[str, int], float] = {}

    if not round_by_number:
        scores.update({entry.entry_id: entry.points for entry in entry_list})
        for entry in entry_list:
            if entry.withdrawn and entry.withdrawal_round is not None:
                missing_rounds = max(0, total_rounds - entry.withdrawal_round)
                virtual_scores[entry.entry_id].extend(
                    [entry.points] * missing_rounds
                )
    else:
        for round_number in range(1, total_rounds + 1):
            round_ = round_by_number.get(round_number)
            virtual_this_round: set[str] = set()
            if round_ is not None:
                games_by_pairing = {
                    game.pairing_id: game for game in round_.games
                }
                for pairing in round_.pairings:
                    white = entry_by_id.get(pairing.white_entry_id)
                    if white is None:
                        raise ValueError(
                            f"Unknown entry {pairing.white_entry_id!r} in pairing"
                        )
                    if pairing.is_bye:
                        scores[white.entry_id] += bye_points
                        virtual_this_round.add(white.entry_id)
                        continue

                    black = entry_by_id.get(pairing.black_entry_id)
                    if black is None:
                        raise ValueError(
                            f"Unknown entry {pairing.black_entry_id!r} in pairing"
                        )
                    game = games_by_pairing.get(pairing.pairing_id)
                    if game is None or game.result is None:
                        continue
                    _, white_score, black_score, result_forfeit = (
                        normalise_result(game.result)
                    )
                    scores[white.entry_id] += white_score
                    scores[black.entry_id] += black_score
                    if game.is_forfeit or result_forfeit:
                        virtual_this_round.update(
                            (white.entry_id, black.entry_id)
                        )
                    else:
                        opponent_ids[white.entry_id].append(black.entry_id)
                        opponent_ids[black.entry_id].append(white.entry_id)
                        sb_contributions[white.entry_id].append(
                            (black.entry_id, white_score)
                        )
                        sb_contributions[black.entry_id].append(
                            (white.entry_id, black_score)
                        )

            for entry in entry_list:
                score_after_round[(entry.entry_id, round_number)] = scores[
                    entry.entry_id
                ]
                if entry.withdrawn and entry.withdrawal_round is not None:
                    if round_number > entry.withdrawal_round:
                        virtual_this_round.add(entry.entry_id)
            for entry_id in virtual_this_round:
                virtual_scores[entry_id].append(
                    score_after_round[(entry_id, round_number)]
                )

    final_scores = scores
    computed: list[
        tuple[TournamentEntry, float, float, float, float, Player, int]
    ] = []
    for entry in entry_list:
        buchholz_values = [
            final_scores[opponent_id]
            for opponent_id in opponent_ids[entry.entry_id]
        ] + virtual_scores[entry.entry_id]
        buchholz = sum(buchholz_values)
        cut1 = sum(sorted(buchholz_values)[1:])
        sonneborn_berger = sum(
            final_scores[opponent_id] * score
            for opponent_id, score in sb_contributions[entry.entry_id]
        )
        player = player_by_id[entry.player_id]
        rating = (
            player.current_rating
            if player.current_rating is not None
            else player.pairing_rating
        )
        computed.append(
            (
                entry,
                final_scores[entry.entry_id],
                cut1,
                buchholz,
                sonneborn_berger,
                player,
                rating,
            )
        )

    ordered = sorted(
        computed,
        key=lambda item: (
            -item[1],
            -item[2],
            -item[3],
            -item[4],
            -item[0].wins,
            -item[6],
            item[0].entry_id,
        ),
    )
    return [
        Standing(
            rank=index,
            entry=entry,
            points=points,
            buchholz_cut1=cut1,
            buchholz=buchholz,
            sonneborn_berger=sb,
            wins=entry.wins,
            rating=rating,
        )
        for index, (entry, points, cut1, buchholz, sb, _, rating) in enumerate(
            ordered, start=1
        )
    ]


class StandingsCalculator:
    """Object-oriented wrapper around :func:`calculate_standings`."""

    def calculate(
        self,
        entries: Iterable[TournamentEntry],
        players: Iterable[Player] | Mapping[str, Player] | _PlayerProvider,
        rounds: Iterable[Round] = (),
        *,
        total_rounds: int | None = None,
        bye_points: float = 1.0,
    ) -> list[Standing]:
        return calculate_standings(
            entries,
            players,
            rounds,
            total_rounds=total_rounds,
            bye_points=bye_points,
        )
