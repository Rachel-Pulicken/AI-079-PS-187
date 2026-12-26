
from dataclasses import dataclass, field


@dataclass
class TournamentEntry:
    entry_id: str
    player_id: str
    tournament_id: str

    points: float = 0.0
    initial_rank: int = 0
    has_received_bye: bool = False
    withdrawn: bool = False
    withdrawal_round: int | None = None

    opponents: list[str] = field(default_factory=list)
    colour_history: list[str] = field(default_factory=list)
    float_history: list[str] = field(default_factory=list)
    wins: int = 0
