from __future__ import annotations
from typing import Protocol
from ..domain.models import GameState

class GameStateRepository(Protocol):  # pragma: no cover
    def load(self, table_id: str) -> GameState: ...  # pragma: no cover
    def save(self, table_id: str, state: GameState) -> None: ...  # pragma: no cover
