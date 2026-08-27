from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class Pot:
    amount: int
    eligible_seats: tuple[int, ...]
    contributors: tuple[int, ...]
    name: str

def build_pots(committed: dict[int,int], folded: set[int]) -> tuple[list[Pot], dict[int,int]]:
    levels = sorted({v for v in committed.values() if v > 0}); prev = 0; pots=[]; refunds={}
    for level in levels:
        contributors = tuple(s for s,v in committed.items() if v >= level)
        amount = (level-prev) * len(contributors)
        if len(contributors) == 1: refunds[contributors[0]] = refunds.get(contributors[0], 0) + amount
        else:
            eligible = tuple(s for s in contributors if s not in folded)
            pots.append(Pot(amount, eligible, contributors, "main" if not pots else f"side_{len(pots)}"))
        prev = level
    return pots, refunds

