from typing import Protocol
class PlayerAdapter(Protocol):  # pragma: no cover
    async def request_action(self, player_view:dict, legal_actions:dict, deadline:float|None)->dict: ...  # pragma: no cover
