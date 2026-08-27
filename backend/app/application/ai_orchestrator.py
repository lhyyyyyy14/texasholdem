from __future__ import annotations
from ..adapters.rule_bots import RuleBot
class AiOrchestrator:
    """Small replaceable facade; scheduling remains owned by TableService."""
    def __init__(self, seed:int|None=None): self.seed=seed
    def bot(self, ai_type:str, seat:int)->RuleBot: return RuleBot(ai_type, (self.seed or 0)+seat)

