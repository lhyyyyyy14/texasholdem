from typing import Protocol
class GameTransport(Protocol):  # pragma: no cover
    async def send(self, message: dict) -> None: ...  # pragma: no cover
