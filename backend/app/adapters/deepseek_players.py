from __future__ import annotations
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, StrictInt, model_validator
from ..domain.ai_context import AIDecisionContext
from .deepseek_client import DeepSeekError


class DecisionResponse(BaseModel):
    model_config=ConfigDict(extra="forbid")
    action: Literal["fold","check","call","bet","raise","all_in"]
    amount: StrictInt|None=None
    @model_validator(mode="after")
    def validate_amount(self):
        if self.action in {"bet","raise"} and self.amount is None: raise ValueError("amount required")
        if self.action not in {"bet","raise"} and self.amount is not None: raise ValueError("amount forbidden")
        return self


class InvalidAgentAction(Exception): pass
class ProviderNotConfigured(Exception): pass


ROLE_DISPLAY={"DS_MARSHAL":"THE MARSHAL","DS_OUTLAW":"THE OUTLAW","DS_PROSPECTOR":"THE PROSPECTOR"}
ROLE_CONFIG={"DS_MARSHAL":{"thinking":"enabled","temperature":0.2},"DS_OUTLAW":{"thinking":"disabled","temperature":0.8},"DS_PROSPECTOR":{"thinking":"enabled","temperature":0.3}}


class DeepSeekPlayer:
    def __init__(self, role: str, client: Any): self.role=role; self.client=client
    async def request_action(self, player_view: dict, legal_actions: dict, deadline: float|None)->dict:
        context=AIDecisionContext.from_player_view(self.role,player_view).as_dict()
        context["big_blind"]=legal_actions.get("big_blind",100)
        try: raw=await self.client.complete(self.role,context)
        except DeepSeekError as exc:
            if exc.kind=="AI_PROVIDER_NOT_CONFIGURED": raise ProviderNotConfigured from exc
            raise
        try:
            decision=DecisionResponse.model_validate_json(raw) if isinstance(raw,str) else DecisionResponse.model_validate(raw)
        except Exception as exc: raise InvalidAgentAction from exc
        if decision.action not in legal_actions.get("actions",()): raise InvalidAgentAction
        if decision.action in {"bet","raise"}:
            lo=legal_actions.get("min_raise_to") if decision.action=="raise" else None; hi=legal_actions.get("max_raise_to") if decision.action=="raise" else None
            if decision.action=="bet": lo=legal_actions.get("big_blind",100); hi=legal_actions.get("max_raise_to") or legal_actions.get("all_in_amount")
            if decision.amount is None or (lo is not None and decision.amount<lo) or (hi is not None and decision.amount>hi): raise InvalidAgentAction
        return decision.model_dump(exclude_none=True)
