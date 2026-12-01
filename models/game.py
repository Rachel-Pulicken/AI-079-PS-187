
from dataclasses import dataclass
from typing import Optional


@dataclass
class Game:
    game_id: str
    pairing_id: str
    result: Optional[str] = None
    is_forfeit: bool = False
    counts_for_elo: bool = True
