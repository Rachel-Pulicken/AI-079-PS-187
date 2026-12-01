
from dataclasses import dataclass, field
from .pairing import Pairing
from .game import Game


@dataclass
class Round:
    round_number: int
    pairings: list[Pairing] = field(default_factory=list)
    games: list[Game] = field(default_factory=list)
    status: str = "PENDING"

    def add_pairing(self, pairing):
        self.pairings.append(pairing)
