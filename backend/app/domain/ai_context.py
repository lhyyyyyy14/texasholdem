from __future__ import annotations
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class AIDecisionContext:
    role: str
    stage: str
    hole_cards: tuple[str, ...]
    community_cards: tuple[str, ...]
    position: dict[str, Any]
    stack: int
    street_committed: int
    hand_committed: int
    total_pot: int
    to_call: int
    effective_stack: int
    legal_actions: tuple[str, ...]
    call_amount: int
    min_raise_to: int | None
    max_raise_to: int | None
    public_history: tuple[dict[str, Any], ...]
    public_players: tuple[dict[str, Any], ...]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_player_view(cls, role: str, player_view: dict[str, Any]) -> "AIDecisionContext":
        self_info=player_view.get("self", {})
        seat_no=self_info.get("seat", 0)
        own=next((s for s in player_view.get("seats", []) if s.get("seat")==seat_no), {})
        hand=player_view.get("hand") or {}
        occupied=[s for s in player_view.get("seats", []) if s.get("occupied") and s.get("status") not in {"ELIMINATED", "FOLDED"}]
        effective=min((s.get("stack", 0) for s in occupied), default=own.get("stack", 0))
        history=tuple({"seat":s["seat"], "last_action":s["last_action"]} for s in player_view.get("seats", []) if s.get("last_action"))
        public_players=tuple({"seat":s.get("seat"),"player_type":s.get("player_type"),"stack":s.get("stack"),"status":s.get("status"),"street_committed":s.get("street_committed"),"hand_committed":s.get("hand_committed"),"last_action":s.get("last_action")} for s in player_view.get("seats",[]) if s.get("occupied") and s.get("seat")!=seat_no)
        return cls(role, hand.get("stage", "PRE_FLOP"), tuple(own.get("hole_cards") or ()), tuple(hand.get("community_cards") or ()), {"seat":seat_no,"button_seat":hand.get("button_seat"),"is_small_blind":own.get("is_small_blind",False),"is_big_blind":own.get("is_big_blind",False)}, own.get("stack",0), own.get("street_committed",0), own.get("hand_committed",0), hand.get("total_pot",0), self_info.get("to_call",0), effective, tuple(self_info.get("legal_actions",())), self_info.get("call_amount",0), self_info.get("min_raise_to") or None, self_info.get("max_raise_to") or None, history[-30:], public_players)
