
from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass
class Player:
    player_id: str
    name: str
    title: str
    birth_date: date
    federation: str
    current_rating: Optional[int] = None
    peak_rating: Optional[int] = None
    rated_games_count: int = 0
    ever_reached_2400: bool = False
    # Eligible games kept until the player qualifies for a provisional rating.
    pending_unrated_games: list = field(default_factory=list)
    # One RatingChange per rated event: previous rating, change, new rating.
    rating_history: list = field(default_factory=list)

    def __post_init__(self):
        if not self.player_id:
            raise ValueError("Player ID cannot be empty")

        if not self.name.strip():
            raise ValueError("Player name cannot be empty")

        if self.current_rating is not None and self.current_rating < 0:
            raise ValueError("Rating cannot be negative")

        if self.rated_games_count < 0:
            raise ValueError("Rated games count cannot be negative")

    @property
    def is_rated(self):
        return self.current_rating is not None
    
  
    @property
    def pairing_rating(self):
        return self.current_rating if self.current_rating is not None else 1000


