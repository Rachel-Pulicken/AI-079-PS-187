
from dataclasses import dataclass
from typing import Optional


@dataclass
class Pairing:
    pairing_id: str
    round_number: int
    board_number: int
    white_entry_id: str
    black_entry_id: Optional[str] = None

    pairing_type: str = "NORMAL"
    colour_exception: bool = False

    @property
    def is_bye(self):
        return self.black_entry_id is None
