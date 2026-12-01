
class InitialRanking:

    # Higher-priority chess titles come first.
    TITLE_ORDER = {
        "GM": 0,
        "IM": 1,
        "WGM": 2,
        "FM": 3,
        "WIM": 4,
        "CM": 5,
        "WFM": 6,
        "WCM": 7,
        "": 8
    }

    def __init__(self, player_manager):
        self.player_manager = player_manager

    def rank_entries(self, entries):

        def ranking_key(entry):
            player = self.player_manager.get_player(entry.player_id)

            is_unrated = player.current_rating is None

            rating_key = (
                -player.current_rating
                if not is_unrated
                else 0
            )

            title_key = self.TITLE_ORDER.get(
                player.title.strip().upper(),
                9
            )

            return (
                is_unrated,
                rating_key,
                title_key,
                player.name.casefold(),
                player.player_id
            )

        ranked_entries = sorted(entries, key=ranking_key)

        for rank, entry in enumerate(ranked_entries, start=1):
            entry.initial_rank = rank

        return ranked_entries
