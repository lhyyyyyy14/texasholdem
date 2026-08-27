from __future__ import annotations
from dataclasses import dataclass
import itertools, secrets

RANKS = "23456789TJQKA"
SUITS = "cdhs"
RANK_VALUE = {r: i + 2 for i, r in enumerate(RANKS)}

@dataclass(frozen=True, order=True)
class Card:
    rank: str
    suit: str
    def __post_init__(self) -> None:
        if self.rank not in RANKS or self.suit not in SUITS: raise ValueError("invalid card")
    def __str__(self) -> str: return self.rank + self.suit

def parse_card(value: str) -> Card: return Card(value[0], value[1])
def deck() -> list[Card]: return [Card(r, s) for s in SUITS for r in RANKS]
def shuffled(rng=None) -> list[Card]:
    cards = deck()
    if rng is None:
        secrets.SystemRandom().shuffle(cards)
    else:
        rng.shuffle(cards)
    return cards

def straight_high(values: list[int]) -> int | None:
    unique = set(values)
    if {14, 2, 3, 4, 5} <= unique: return 5
    for high in range(14, 4, -1):
        if set(range(high - 4, high + 1)) <= unique: return high
    return None

