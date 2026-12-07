"""Human-readable formatting for pairings, standings, and rating changes."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from models.pairing import Pairing
from models.player import Player
from models.tournament_entry import TournamentEntry
from modules.elo_rating import RatingChange
from modules.standings import Standing


def format_round_pairings(
    pairings: Iterable[Pairing],
    entries: Iterable[TournamentEntry] | Mapping[str, TournamentEntry],
    players: Iterable[Player] | Mapping[str, Player] = (),
) -> str:
    entry_lookup = (
        {entry.entry_id: entry for entry in entries.values()}
        if isinstance(entries, Mapping)
        else {entry.entry_id: entry for entry in entries}
    )
    player_lookup = (
        dict(players)
        if isinstance(players, Mapping)
        else {player.player_id: player for player in players}
    )

    def display(entry_id: str | None) -> str:
        if entry_id is None:
            return "BYE"
        entry = entry_lookup[entry_id]
        player = player_lookup.get(entry.player_id)
        return player.name if player is not None else entry.player_id

    lines = ["Board | White | Black | Flags"]
    for pairing in sorted(pairings, key=lambda item: item.board_number):
        flags = []
        if pairing.is_bye:
            flags.append("BYE")
        if pairing.pairing_type.upper() != "NORMAL" and not pairing.is_bye:
            flags.append(pairing.pairing_type)
        if pairing.colour_exception:
            flags.append("colour exception")
        lines.append(
            f"{pairing.board_number} | {display(pairing.white_entry_id)} | "
            f"{display(pairing.black_entry_id)} | {', '.join(flags) or '-'}"
        )
    return "\n".join(lines)


def format_standings(standings: Iterable[Standing]) -> str:
    lines = [
        "Rank | Player | Points | Buchholz Cut-1 | Buchholz | "
        "Sonneborn-Berger | Wins | Rating"
    ]
    for standing in standings:
        lines.append(
            f"{standing.rank} | {standing.entry.player_id} | "
            f"{standing.points:g} | {standing.buchholz_cut1:g} | "
            f"{standing.buchholz:g} | {standing.sonneborn_berger:g} | "
            f"{standing.wins} | {standing.rating}"
        )
    return "\n".join(lines)


def format_rating_report(changes: Iterable[RatingChange]) -> str:
    lines = ["Player | Previous | Change | New rating | Status"]
    for change in changes:
        previous = "Unrated" if change.previous_rating is None else str(
            change.previous_rating
        )
        new_rating = "Unrated" if change.new_rating is None else str(
            change.new_rating
        )
        delta = "-" if change.change is None else f"{change.change:+d}"
        status = "Provisional" if change.provisional else "Rated"
        lines.append(
            f"{change.player_id} | {previous} | {delta} | {new_rating} | {status}"
        )
    return "\n".join(lines)
