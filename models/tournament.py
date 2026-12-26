
from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass
class Tournament:
    tournament_id: str
    name: str
    total_rounds: int
    bye_points: float = 1.0
    current_round: int = 0
    status: str = "CREATED"
    end_date: Optional[date] = None

    def __post_init__(self):
        if self.total_rounds < 1:
            raise ValueError("Tournament must have at least one round")

        if self.bye_points < 0:
            raise ValueError("Bye points cannot be negative")
