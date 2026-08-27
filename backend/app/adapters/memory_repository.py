from __future__ import annotations
from copy import deepcopy
from ..domain.models import GameState
class MemoryRepository:
    def __init__(self): self._states:dict[str,GameState]={}
    def load(self, table_id:str)->GameState: return deepcopy(self._states[table_id])
    def save(self, table_id:str, state:GameState)->None: self._states[table_id]=deepcopy(state)

