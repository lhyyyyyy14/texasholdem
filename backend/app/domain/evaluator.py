from __future__ import annotations
from dataclasses import dataclass
from collections import Counter
from itertools import combinations
from .cards import Card, RANK_VALUE, straight_high

NAMES = {8:"皇家同花顺",7:"同花顺",6:"四条",5:"葫芦",4:"同花",3:"顺子",2:"三条",1:"两对",0:"一对",-1:"高牌"}

@dataclass(frozen=True)
class HandValue:
    category: int
    tiebreak: tuple[int, ...]
    best_five: tuple[str, ...]
    hand_name: str
    def __lt__(self, other: "HandValue") -> bool: return (self.category, self.tiebreak) < (other.category, other.tiebreak)

def evaluate_five(cards: list[Card]) -> HandValue:
    vals = sorted((RANK_VALUE[c.rank] for c in cards), reverse=True)
    counts = Counter(vals); groups = sorted(((n, v) for v,n in counts.items()), reverse=True)
    flush = len({c.suit for c in cards}) == 1
    sh = straight_high(vals)
    if flush and sh == 14: cat, tie = 8, (14,)
    elif flush and sh: cat, tie = 7, (sh,)
    elif groups[0][0] == 4: cat, tie = 6, (groups[0][1], groups[1][1])
    elif groups[0][0] == 3 and groups[1][0] == 2: cat, tie = 5, (groups[0][1], groups[1][1])
    elif flush: cat, tie = 4, tuple(vals)
    elif sh: cat, tie = 3, (sh,)
    elif groups[0][0] == 3: cat, tie = 2, (groups[0][1], *sorted((v for v,n in counts.items() if n == 1), reverse=True))
    elif groups[0][0] == 2 and groups[1][0] == 2:
        pairs = sorted((v for v,n in counts.items() if n == 2), reverse=True); cat, tie = 1, (*pairs, max(v for v,n in counts.items() if n == 1))
    elif groups[0][0] == 2: cat, tie = 0, (groups[0][1], *sorted((v for v,n in counts.items() if n == 1), reverse=True))
    else: cat, tie = -1, tuple(vals)
    ordered = tuple(str(c) for c in cards)
    return HandValue(cat, tie, ordered, NAMES[cat])

def evaluate(cards: list[Card]) -> HandValue:
    if len(cards) < 5: raise ValueError("at least five cards required")
    return max(evaluate_five(list(combo)) for combo in combinations(cards, 5))

