from __future__ import annotations
from typing import Any, Protocol


class LLMClient(Protocol):
    async def complete(self, role: str, context: dict[str, Any]) -> str | dict[str, Any]: ...

    async def close(self) -> None: ...
