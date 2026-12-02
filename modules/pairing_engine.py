"""Swiss-system score-group pairing and round validation."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from models.pairing import Pairing
from models.tournament_entry import TournamentEntry

_WHITE = "WHITE"
_BLACK = "BLACK"
_DOWN_MARKERS = {
    "DOWN",
    "DOWNFLOAT",
    "DOWNFLOATER",
    "DOWN_FLOAT",
    "FLOAT_DOWN",
}

_Match = tuple[TournamentEntry, TournamentEntry, str, str]


class PairingError(ValueError):
    """Raised when a round cannot be paired without violating its rules."""


def _rank_key(entry: TournamentEntry, position: int = 0) -> tuple[int, int]:
    rank = entry.initial_rank if entry.initial_rank > 0 else 10**9 + position
    return rank, position


def _ordered_entries(
    entries: Iterable[TournamentEntry],
) -> list[TournamentEntry]:
    indexed = list(enumerate(entries))
    return [
        entry
        for _, entry in sorted(
            indexed, key=lambda item: _rank_key(item[1], item[0])
        )
    ]


def form_score_groups(
    entries: Iterable[TournamentEntry],
) -> list[list[TournamentEntry]]:
    """Group active entries by points, descending, preserving rank in ties."""
    groups_by_score: dict[float, list[TournamentEntry]] = {}
    for entry in entries:
        if not entry.withdrawn:
            groups_by_score.setdefault(entry.points, []).append(entry)

    return [
        _ordered_entries(groups_by_score[score])
        for score in sorted(groups_by_score, reverse=True)
    ]


def split_s1_s2(
    score_group: Sequence[TournamentEntry],
) -> tuple[list[TournamentEntry], list[TournamentEntry]]:
    """Split a ranked group into upper S1 and lower S2 halves.

    For an odd-sized group S1 contains the extra player; the pairing workflow
    floats one player before attempting to pair that group.
    """
    ranked = _ordered_entries(score_group)
    midpoint = (len(ranked) + 1) // 2
    return ranked[:midpoint], ranked[midpoint:]


def _split_in_group_order(
    score_group: Sequence[TournamentEntry],
) -> tuple[list[TournamentEntry], list[TournamentEntry]]:
    midpoint = (len(score_group) + 1) // 2
    return list(score_group[:midpoint]), list(score_group[midpoint:])


def _entry_lookup(
    entries: Iterable[TournamentEntry] | Mapping[str, TournamentEntry],
) -> dict[str, TournamentEntry]:
    if isinstance(entries, Mapping):
        return dict(entries)
    return {entry.entry_id: entry for entry in entries}


def _has_met(first: TournamentEntry, second: TournamentEntry) -> bool:
    return (
        second.player_id in first.opponents
        or second.entry_id in first.opponents
        or first.player_id in second.opponents
        or first.entry_id in second.opponents
    )


def validate_no_rematches(
    pairings: Iterable[Pairing],
    entries: Iterable[TournamentEntry] | Mapping[str, TournamentEntry],
) -> None:
    """Raise PairingError if a pairing repeats an opponent from either history."""
    lookup = _entry_lookup(entries)
    for pairing in pairings:
        if pairing.is_bye:
            continue
        try:
            white = lookup[pairing.white_entry_id]
            black = lookup[pairing.black_entry_id]
        except KeyError as error:
            raise PairingError(
                f"Pairing references unknown tournament entry {error.args[0]!r}"
            ) from error
        if _has_met(white, black):
            raise PairingError(
                f"Rematch is not allowed: {white.player_id} vs {black.player_id}"
            )


def _normalise_colour(colour: str) -> str:
    normalised = colour.strip().upper()
    if normalised in {"W", _WHITE}:
        return _WHITE
    if normalised in {"B", _BLACK}:
        return _BLACK
    raise PairingError(f"Unknown colour in colour history: {colour!r}")


def _colour_history(entry: TournamentEntry) -> list[str]:
    return [_normalise_colour(colour) for colour in entry.colour_history]


def _colour_balance(history: Sequence[str]) -> int:
    return history.count(_WHITE) - history.count(_BLACK)


def _colour_is_legal(entry: TournamentEntry, colour: str) -> bool:
    history = _colour_history(entry)
    if len(history) >= 2 and history[-1] == history[-2] == colour:
        return False
    new_balance = _colour_balance(history) + (
        1 if colour == _WHITE else -1
    )
    return -2 <= new_balance <= 2


def _preferred_colour_assignments(
    first: TournamentEntry,
    second: TournamentEntry,
) -> list[tuple[str, str]]:
    first_history = _colour_history(first)
    second_history = _colour_history(second)

    first_due = (
        _BLACK if first_history[-1] == _WHITE else _WHITE
    ) if first_history else None
    second_due = (
        _BLACK if second_history[-1] == _WHITE else _WHITE
    ) if second_history else None

    first_is_higher = (
        first.initial_rank < second.initial_rank
        if first.initial_rank and second.initial_rank
        else True
    )

    if first_due and first_due == second_due:
        first_preferred = first_due if first_is_higher else (
            _BLACK if first_due == _WHITE else _WHITE
        )
    elif first_due:
        first_preferred = first_due
    elif second_due:
        first_preferred = _BLACK if second_due == _WHITE else _WHITE
    else:
        first_preferred = _WHITE if first_is_higher else _BLACK

    candidates = [
        (first_preferred, _BLACK if first_preferred == _WHITE else _WHITE),
        (_BLACK if first_preferred == _WHITE else _WHITE, first_preferred),
    ]
    return [
        (first_colour, second_colour)
        for first_colour, second_colour in candidates
        if _colour_is_legal(first, first_colour)
        and _colour_is_legal(second, second_colour)
    ]


def assign_colours(
    first: TournamentEntry,
    second: TournamentEntry,
) -> tuple[str, str]:
    """Return (white entry ID, black entry ID) using due colours when legal."""
    if first.entry_id == second.entry_id:
        raise PairingError("A player cannot be paired against themselves")
    assignments = _preferred_colour_assignments(first, second)
    if not assignments:
        raise PairingError(
            f"No legal colour assignment for {first.player_id} "
            f"and {second.player_id}"
        )
    first_colour, second_colour = assignments[0]
    if first_colour == _WHITE:
        return first.entry_id, second.entry_id
    return second.entry_id, first.entry_id


def select_bye(entries: Iterable[TournamentEntry]) -> TournamentEntry:
    """Choose the lowest-ranked eligible entry in the lowest eligible group."""
    groups = form_score_groups(entries)
    if not groups:
        raise PairingError("Cannot select a bye: there are no active players")

    for group in reversed(groups):
        eligible = [
            entry for entry in group if not entry.has_received_bye
        ]
        if eligible:
            return max(
                enumerate(eligible),
                key=lambda item: _rank_key(item[1], item[0]),
            )[1]

    raise PairingError(
        "Cannot assign a bye: every active player has already received one"
    )


def _float_was_down_last_round(
    entry: TournamentEntry,
    round_number: int,
) -> bool:
    if not entry.float_history:
        return False
    latest = entry.float_history[-1].strip().upper()
    if ":" in latest:
        round_text, marker = latest.rsplit(":", 1)
        try:
            return int(round_text) == round_number - 1 and marker in _DOWN_MARKERS
        except ValueError:
            return marker in _DOWN_MARKERS
    return latest in _DOWN_MARKERS


def validate_final_pairings(
    pairings: Sequence[Pairing],
    active_entries: Iterable[TournamentEntry],
    round_number: int,
    floaters: Iterable[TournamentEntry] = (),
) -> None:
    """Validate coverage, uniqueness, rematches, colours, byes, floats, boards."""
    active = {entry.entry_id: entry for entry in active_entries if not entry.withdrawn}
    if not active:
        raise PairingError("Cannot validate a round with no active players")

    expected_byes = len(active) % 2
    actual_byes = sum(pairing.is_bye for pairing in pairings)
    if actual_byes != expected_byes:
        raise PairingError(
            f"Expected {expected_byes} bye(s), found {actual_byes}"
        )
    if [pairing.board_number for pairing in pairings] != list(
        range(1, len(pairings) + 1)
    ):
        raise PairingError("Board numbers must be sequential starting at 1")

    seen: set[str] = set()
    for pairing in pairings:
        if pairing.round_number != round_number:
            raise PairingError(
                f"Pairing {pairing.pairing_id} belongs to round "
                f"{pairing.round_number}, not round {round_number}"
            )
        white = active.get(pairing.white_entry_id)
        if white is None:
            raise PairingError(
                f"Pairing references inactive or unknown entry "
                f"{pairing.white_entry_id!r}"
            )
        if white.entry_id in seen:
            raise PairingError(f"Entry {white.entry_id} appears more than once")
        seen.add(white.entry_id)

        if pairing.is_bye:
            if white.has_received_bye:
                raise PairingError(
                    f"Entry {white.player_id} has already received a bye"
                )
            if pairing.pairing_type.upper() != "BYE":
                raise PairingError("A bye pairing must have pairing_type='BYE'")
            continue

        black = active.get(pairing.black_entry_id)
        if black is None:
            raise PairingError(
                f"Pairing references inactive or unknown entry "
                f"{pairing.black_entry_id!r}"
            )
        if black.entry_id == white.entry_id:
            raise PairingError("A player cannot be paired against themselves")
        if black.entry_id in seen:
            raise PairingError(f"Entry {black.entry_id} appears more than once")
        seen.add(black.entry_id)
        if _has_met(white, black):
            raise PairingError(
                f"Rematch is not allowed: {white.player_id} vs {black.player_id}"
            )

        if not _colour_is_legal(white, _WHITE):
            raise PairingError(
                f"{white.player_id} cannot legally receive White"
            )
        if not _colour_is_legal(black, _BLACK):
            raise PairingError(
                f"{black.player_id} cannot legally receive Black"
            )
        preferred = _preferred_colour_assignments(white, black)
        if not preferred or preferred[0] != (_WHITE, _BLACK):
            raise PairingError(
                f"Pairing does not respect due colours for {white.player_id} "
                f"and {black.player_id}"
            )

    if seen != set(active):
        missing = sorted(set(active) - seen)
        raise PairingError(f"Active players are not paired: {', '.join(missing)}")

    for floater in floaters:
        if floater.entry_id not in active:
            raise PairingError(f"Inactive entry {floater.entry_id} cannot float")
        if _float_was_down_last_round(floater, round_number):
            raise PairingError(
                f"Entry {floater.player_id} cannot float down in consecutive rounds"
            )


class SwissPairingEngine:
    """Generate legal Swiss rounds from tournament-entry state."""

    def __init__(self, bye_points: float = 1.0) -> None:
        if bye_points < 0:
            raise ValueError("Bye points cannot be negative")
        self.bye_points = bye_points
        self._rank_order: dict[str, int] = {}

    def _rank(self, entry: TournamentEntry) -> int:
        return self._rank_order.get(
            entry.entry_id,
            entry.initial_rank if entry.initial_rank > 0 else 10**9,
        )

    def _ordered(self, entries: Iterable[TournamentEntry]) -> list[TournamentEntry]:
        return sorted(entries, key=self._rank)

    def _can_pair(
        self,
        first: TournamentEntry,
        second: TournamentEntry,
    ) -> bool:
        return (
            first.entry_id != second.entry_id
            and not _has_met(first, second)
            and bool(_preferred_colour_assignments(first, second))
        )

    def _make_match(
        self,
        first: TournamentEntry,
        second: TournamentEntry,
    ) -> _Match | None:
        if not self._can_pair(first, second):
            return None
        white_id, black_id = assign_colours(first, second)
        return first, second, white_id, black_id

    def _search_cross_pairs(
        self,
        s1: Sequence[TournamentEntry],
        s2: Sequence[TournamentEntry],
        forced_pair: tuple[TournamentEntry, TournamentEntry] | None = None,
    ) -> list[_Match] | None:
        """Find the lexicographically smallest legal complete S1/S2 matching.

        The exchange key is built from each S1 player's original S2 position:
        (absolute displacement from the natural position, original position).
        Depth-first search follows that key order, so its first complete
        matching is the globally smallest legal exchange, not merely a local
        greedy choice.
        """
        s2_positions = {entry.entry_id: index for index, entry in enumerate(s2)}
        assignments: dict[int, tuple[int, _Match]] = {}
        if forced_pair is not None:
            first, second = forced_pair
            if first not in s1 or second not in s2:
                return None
            match = self._make_match(first, second)
            if match is None:
                return None
            assignments[s1.index(first)] = (s2_positions[second.entry_id], match)

        solutions: list[_Match] = []

        def search(index: int, unused_positions: set[int]) -> bool:
            if index == len(s1):
                solutions.extend(assignments[i][1] for i in range(len(s1)))
                return True

            if index in assignments:
                return search(index + 1, unused_positions)

            first = s1[index]
            candidates = sorted(
                unused_positions,
                key=lambda position: (abs(position - index), position),
            )
            for position in candidates:
                second = s2[position]
                match = self._make_match(first, second)
                if match is None:
                    continue
                assignments[index] = (position, match)
                if search(index + 1, unused_positions - {position}):
                    return True
                del assignments[index]
            return False

        if len(s1) != len(s2) or len(assignments) > len(s1):
            return None
        return (
            solutions
            if search(0, set(range(len(s2))) - {
                position for position, _ in assignments.values()
            })
            else None
        )

    def _pair_group(
        self,
        group: Sequence[TournamentEntry],
        downfloater: TournamentEntry | None = None,
    ) -> list[_Match] | None:
        if len(group) % 2:
            return None
        s1, s2 = _split_in_group_order(group)
        if len(s1) != len(s2):
            return None

        # A floater tries every legal opponent in rank order. If the opponent
        # is in the same half, exchange their half membership with the smallest
        # positional change so the final pairing remains cross-half.
        if downfloater is not None:
            candidates = self._ordered(
                entry for entry in group
                if entry != downfloater and self._can_pair(downfloater, entry)
            )
            for candidate in candidates:
                if downfloater in s1 and candidate in s2:
                    partitions = [(s1, s2)]
                elif downfloater in s2 and candidate in s1:
                    partitions = [(s1, s2)]
                elif downfloater in s1 and candidate in s1:
                    original_position = s1.index(candidate)
                    partitions = [
                        (
                            [exchange if entry == candidate else entry
                             for entry in s1],
                            [candidate if entry == exchange else entry
                             for entry in s2],
                        )
                        for exchange in sorted(
                            s2,
                            key=lambda entry: (
                                abs(
                                    original_position
                                    - (len(s1) + s2.index(entry))
                                ),
                                len(s1) + s2.index(entry),
                            ),
                        )
                    ]
                else:
                    original_position = s2.index(candidate)
                    partitions = [
                        (
                            [candidate if entry == exchange else entry
                             for entry in s1],
                            [exchange if entry == candidate else entry
                             for entry in s2],
                        )
                        for exchange in sorted(
                            s1,
                            key=lambda entry: (
                                abs(
                                    s1.index(entry)
                                    - (len(s1) + original_position)
                                ),
                                s1.index(entry),
                            ),
                        )
                    ]

                for candidate_s1, candidate_s2 in partitions:
                    if downfloater in candidate_s1:
                        forced = (downfloater, candidate)
                    else:
                        forced = (candidate, downfloater)
                    result = self._search_cross_pairs(
                        candidate_s1, candidate_s2, forced_pair=forced
                    )
                    if result is not None:
                        return result

        cross_pairs = self._search_cross_pairs(s1, s2)
        return cross_pairs

    def _potential_float_partners(
        self,
        floater: TournamentEntry,
        next_group: Sequence[TournamentEntry],
    ) -> list[TournamentEntry]:
        """Return every legal next-group opponent, ordered by initial rank."""
        return self._ordered(
            entry
            for entry in next_group
            if self._can_pair(floater, entry)
        )

    def _pair_score_groups(
        self,
        score_groups: Sequence[Sequence[TournamentEntry]],
        round_number: int,
    ) -> tuple[list[_Match], list[TournamentEntry]] | None:
        def solve(
            group_index: int,
            incoming: list[TournamentEntry],
        ) -> tuple[list[_Match], list[TournamentEntry]] | None:
            if group_index == len(score_groups):
                return ([], []) if not incoming else None

            native_group = self._ordered(score_groups[group_index])
            current = incoming + native_group
            if len(current) % 2 == 0:
                group_matches = self._pair_group(
                    current, incoming[0] if incoming else None
                )
                if group_matches is None:
                    return None
                remainder = solve(group_index + 1, [])
                if remainder is None:
                    return None
                return group_matches + remainder[0], remainder[1]

            if group_index + 1 == len(score_groups):
                return None

            candidates = [
                entry for entry in current
                if entry not in incoming
                and not _float_was_down_last_round(entry, round_number)
            ]
            choices: list[
                tuple[int, int, TournamentEntry, TournamentEntry]
            ] = []
            for candidate in candidates:
                partners = self._potential_float_partners(
                    candidate, score_groups[group_index + 1]
                )
                if partners:
                    choices.append(
                        (
                            self._rank(partners[0]),
                            -self._rank(candidate),
                            candidate,
                            partners[0],
                        )
                    )
            choices.sort(key=lambda choice: (choice[0], choice[1]))

            for _, _, floater, _ in choices:
                remaining = [entry for entry in current if entry != floater]
                group_matches = self._pair_group(remaining)
                if group_matches is None:
                    continue
                remainder = solve(group_index + 1, [floater])
                if remainder is not None:
                    return (
                        group_matches + remainder[0],
                        [floater] + remainder[1],
                    )
            return None

        return solve(0, [])

    def handle_floaters(
        self,
        score_groups: Sequence[Sequence[TournamentEntry]],
        round_number: int,
    ) -> tuple[list[_Match], list[TournamentEntry]]:
        """Resolve odd score groups and cascade downfloaters by backtracking."""
        result = self._pair_score_groups(score_groups, round_number)
        if result is None:
            raise PairingError(
                "No legal pairing exists after score-group float and rematch "
                "alternatives were explored"
            )
        return result

    def generate_round_pairings(
        self,
        entries: Iterable[TournamentEntry],
        round_number: int,
    ) -> list[Pairing]:
        """Generate, validate, and record one complete tournament round.

        Opponent/colour/float history and bye state are committed only after
        every pairing has passed validation. A bye is awarded immediately to
        ``TournamentEntry.points`` using this engine's configured bye value.
        The bye recipient is marked as having received a bye to prevent a
        second award. Pramith's results module must use the points already
        updated here and must not award those bye points again.
        """
        if round_number < 1:
            raise ValueError("Round number must be at least one")

        all_entries = list(entries)
        if len({entry.entry_id for entry in all_entries}) != len(all_entries):
            raise PairingError("Tournament entry IDs must be unique")
        if len({entry.player_id for entry in all_entries}) != len(all_entries):
            raise PairingError("A player may have only one entry in a tournament")
        self._rank_order = {
            entry.entry_id: (
                entry.initial_rank if entry.initial_rank > 0 else 10**9 + index
            )
            for index, entry in enumerate(all_entries)
        }
        active = [entry for entry in all_entries if not entry.withdrawn]
        if not active:
            raise PairingError("Cannot generate a round with no active players")

        bye_entry = select_bye(active) if len(active) % 2 else None
        score_groups = form_score_groups(
            entry for entry in active if entry != bye_entry
        )
        try:
            matches, floaters = self.handle_floaters(score_groups, round_number)
        except PairingError as error:
            raise PairingError(
                f"Round {round_number} could not be paired: {error}"
            ) from error

        pairings: list[Pairing] = []
        board_number = 1
        for first, second, white_id, black_id in matches:
            pairings.append(
                Pairing(
                    pairing_id=f"R{round_number}-B{board_number}",
                    round_number=round_number,
                    board_number=board_number,
                    white_entry_id=white_id,
                    black_entry_id=black_id,
                )
            )
            board_number += 1

        if bye_entry is not None:
            pairings.append(
                Pairing(
                    pairing_id=f"R{round_number}-B{board_number}",
                    round_number=round_number,
                    board_number=board_number,
                    white_entry_id=bye_entry.entry_id,
                    black_entry_id=None,
                    pairing_type="BYE",
                )
            )

        validate_final_pairings(pairings, active, round_number, floaters)

        # Commit pairing state only after the complete round validates.
        match_by_entry = {
            entry.entry_id: (opponent, colour)
            for first, second, white_id, black_id in matches
            for entry, opponent, colour in (
                (first, second, _WHITE if white_id == first.entry_id else _BLACK),
                (second, first, _WHITE if black_id == second.entry_id else _BLACK),
            )
        }
        floater_ids = {entry.entry_id for entry in floaters}
        for entry in active:
            entry.float_history.append(
                f"{round_number}:DOWN"
                if entry.entry_id in floater_ids
                else f"{round_number}:NONE"
            )
            if entry.entry_id in match_by_entry:
                opponent, colour = match_by_entry[entry.entry_id]
                entry.opponents.append(opponent.player_id)
                entry.colour_history.append(colour)

        if bye_entry is not None:
            bye_entry.has_received_bye = True
            bye_entry.points += self.bye_points
        return pairings


def generate_round_pairings(
    entries: Iterable[TournamentEntry],
    round_number: int,
    bye_points: float = 1.0,
) -> list[Pairing]:
    """Convenience function to generate a round with a configured bye score."""
    return SwissPairingEngine(bye_points).generate_round_pairings(
        entries, round_number
    )


def handle_floaters(
    score_groups: Sequence[Sequence[TournamentEntry]],
    round_number: int,
    bye_points: float = 1.0,
) -> tuple[list[_Match], list[TournamentEntry]]:
    """Resolve floaters and legal pairings across already-formed score groups."""
    return SwissPairingEngine(bye_points).handle_floaters(
        score_groups, round_number
    )
