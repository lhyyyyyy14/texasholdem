from .table_service import TableService
class SessionService:
    def __init__(self, table:TableService): self.table=table
    def create_or_resume(self, player_token:str|None=None)->dict:
        token,resumed=self.table.session(player_token)
        return {"player_token":token,"player_id":"local-player","table_id":"local","resumed":resumed}

