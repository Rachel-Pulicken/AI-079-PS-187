
from models.tournament import Tournament
from models.tournament_entry import TournamentEntry


class TournamentManager:

    def __init__(self, player_manager):
        self.player_manager = player_manager
        self.tournaments = {}
        self.entries = {}

    def create_tournament(self, tournament_id, name, total_rounds, bye_points=1.0, end_date=None):

        if tournament_id in self.tournaments:
            raise ValueError("Tournament ID already exists")

        tournament = Tournament(
            tournament_id=tournament_id,
            name=name,
            total_rounds=total_rounds,
            bye_points=bye_points,
            end_date=end_date
        )

        self.tournaments[tournament_id] = tournament
        self.entries[tournament_id] = {}

        return tournament

    def get_tournament(self, tournament_id):

        if tournament_id not in self.tournaments:
            raise ValueError("Tournament not found")

        return self.tournaments[tournament_id]

    def add_player_to_tournament(self, tournament_id, player_id):

        tournament = self.get_tournament(tournament_id)

        if tournament.status != "CREATED":
            raise ValueError("Cannot add players after tournament has started")

        player = self.player_manager.get_player(player_id)

        tournament_entries = self.entries[tournament_id]

        if player_id in tournament_entries:
            raise ValueError("Player already registered in this tournament")

        entry = TournamentEntry(
            entry_id=f"{tournament_id}_{player_id}",
            player_id=player_id,
            tournament_id=tournament_id
        )

        tournament_entries[player_id] = entry

        return entry

    def get_tournament_players(self, tournament_id):

        self.get_tournament(tournament_id)

        return list(self.entries[tournament_id].values())

    def start_tournament(self, tournament_id):

        tournament = self.get_tournament(tournament_id)

        if tournament.status != "CREATED":
            raise ValueError("Tournament has already started")

        if len(self.entries[tournament_id]) < 2:
            raise ValueError("At least two players are required")

        tournament.status = "IN_PROGRESS"

        return tournament

    def complete_tournament(self, tournament_id):

        tournament = self.get_tournament(tournament_id)

        if tournament.status != "IN_PROGRESS":
            raise ValueError("Tournament is not in progress")

        tournament.status = "COMPLETED"

        return tournament
