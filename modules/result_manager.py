"""Record tournament results and withdrawals."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from models.game import Game
from models.pairing import Pairing
from models.tournament_entry import TournamentEntry

_RESULT_SCORES = {
    "1-0": (1.0, 0.0),
    "0-1": (0.0, 1.0),
    "1/2-1/2": (0.5, 0.5),
    "0.5-0.5": (0.5, 0.5),
}


def normalise_result(result: str) -> tuple[str, float, float, bool]:
    """Return canonical result, white/black scores, and forfeit status."""
    value = result.strip().upper().replace(" ", "")
    forfeit = value.startswith("FORFEIT_")
    if value == "FORFEIT_WIN":
        value = "1-0"
    elif value == "FORFEIT_LOSS":
        value = "0-1"
    elif value.endswith("F") and value[:-1] in _RESULT_SCORES:
        value = value[:-1]
        forfeit = True

    scores = _RESULT_SCORES.get(value)
    if scores is None:
        raise ValueError(f"Unsupported game result: {result!r}")
    canonical = "1/2-1/2" if scores == (0.5, 0.5) else value
    return canonical, scores[0], scores[1], forfeit


def _entry_lookup(
    entries: Iterable[TournamentEntry] | Mapping[str, TournamentEntry],
) -> dict[str, TournamentEntry]:
    if isinstance(entries, Mapping):
        return {entry.entry_id: entry for entry in entries.values()}
    return {entry.entry_id: entry for entry in entries}


class ResultManager:
    """Applies results to the tournament-entry and game records."""

    def record_result(
        self,
        pairing: Pairing,
        game: Game | None,
        entries: Iterable[TournamentEntry] | Mapping[str, TournamentEntry],
        result: str,
        *,
        is_forfeit: bool = False,
    ) -> Game | None:
        if pairing.is_bye:
            if result.strip().upper() != "BYE":
                raise ValueError("A bye pairing must be recorded with result='BYE'")
            self.record_bye(pairing, entries)
            return game
        if game is None:
            raise ValueError("A game record is required for a non-bye pairing")
        if game.pairing_id != pairing.pairing_id:
            raise ValueError("Game and pairing IDs do not match")
        if game.result is not None:
            raise ValueError("Game result has already been recorded")

        canonical, white_score, black_score, result_is_forfeit = (
            normalise_result(result)
        )
        white_entry, black_entry = self._paired_entries(pairing, entries)
        for entry in (white_entry, black_entry):
            if entry.withdrawn and entry.withdrawal_round is not None:
                if pairing.round_number > entry.withdrawal_round:
                    raise ValueError("Cannot record a game after an entry withdrew")

        game.result = canonical
        game.is_forfeit = is_forfeit or result_is_forfeit
        game.counts_for_elo = not game.is_forfeit
        white_entry.points += white_score
        black_entry.points += black_score
        if white_score == 1.0:
            white_entry.wins += 1
        elif black_score == 1.0:
            black_entry.wins += 1
        return game

    def record_forfeit(
        self,
        pairing: Pairing,
        game: Game,
        entries: Iterable[TournamentEntry] | Mapping[str, TournamentEntry],
        winner_entry_id: str,
    ) -> Game:
        if winner_entry_id == pairing.white_entry_id:
            result = "1-0"
        elif winner_entry_id == pairing.black_entry_id:
            result = "0-1"
        else:
            raise ValueError("Forfeit winner must be one of the paired entries")
        recorded = self.record_result(
            pairing, game, entries, result, is_forfeit=True
        )
        if recorded is None:
            raise ValueError("A forfeit result must reference a game")
        return recorded

    def record_bye(
        self,
        pairing: Pairing,
        entries: Iterable[TournamentEntry] | Mapping[str, TournamentEntry],
    ) -> None:
        if not pairing.is_bye or pairing.pairing_type.upper() != "BYE":
            raise ValueError("Pairing is not a valid bye")
        entry = _entry_lookup(entries).get(pairing.white_entry_id)
        if entry is None:
            raise ValueError(f"Unknown tournament entry {pairing.white_entry_id!r}")
        # SwissPairingEngine awards the bye points when it creates the pairing.
        if not entry.has_received_bye:
            raise ValueError("Bye points must be awarded by the pairing engine")

    @staticmethod
    def withdraw(entry: TournamentEntry, round_number: int) -> TournamentEntry:
        """Mark an entry withdrawn after the specified round has completed."""
        if round_number < 1:
            raise ValueError("Withdrawal round must be at least one")
        if entry.withdrawn:
            raise ValueError(f"Entry {entry.entry_id} has already withdrawn")
        entry.withdrawn = True
        entry.withdrawal_round = round_number
        return entry

    @staticmethod
    def _paired_entries(
        pairing: Pairing,
        entries: Iterable[TournamentEntry] | Mapping[str, TournamentEntry],
    ) -> tuple[TournamentEntry, TournamentEntry]:
        lookup = _entry_lookup(entries)
        try:
            return lookup[pairing.white_entry_id], lookup[pairing.black_entry_id]
        except KeyError as error:
            raise ValueError(
                f"Pairing references unknown tournament entry {error.args[0]!r}"
            ) from error
