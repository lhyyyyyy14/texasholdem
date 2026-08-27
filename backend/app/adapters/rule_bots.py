from __future__ import annotations
import random
from ..domain.cards import parse_card
from ..domain.evaluator import evaluate
class RuleBot:
    def __init__(self, ai_type:str, seed:int|None=None): self.ai_type=ai_type; self.random=random.Random(seed)
    async def request_action(self, player_view, legal_actions, deadline):
        acts=legal_actions["actions"]
        own=[]; own_seat=player_view.get("self",{}).get("seat")
        for seat in player_view.get("seats",[]):
            if seat.get("seat")==own_seat and seat.get("hole_cards") not in (None,["??","??"]): own=seat["hole_cards"]
        board=(player_view.get("hand") or {}).get("community_cards",[])
        strength=self._strength(own,board)
        pot=max(0,(player_view.get("hand") or {}).get("total_pot",0)); call=legal_actions.get("call_amount",0); odds=call/max(1,pot+call)
        stack=next((s.get("stack",0) for s in player_view.get("seats",[]) if s.get("seat")==own_seat),0)
        position=(player_view.get("hand") or {}).get("button_seat")==own_seat
        raise_action=self._raise(acts,legal_actions)
        bet_action=self._bet(acts,legal_actions)
        if self.ai_type=="TIGHT":
            if "fold" in acts and strength<.32 and (odds>.08 or self.random.random()<.55): return {"action":"fold"}
            if strength>.66 and (raise_action or bet_action): return raise_action or bet_action
            if "call" in acts and strength>=.35 and odds<.30:return {"action":"call"}
        elif self.ai_type=="MANIAC":
            if raise_action and self.random.random()<.72:return raise_action
            if bet_action and self.random.random()<.72:return bet_action
            if "call" in acts and (strength>.2 or self.random.random()<.5):return {"action":"call"}
        elif self.ai_type=="FISH":
            if "call" in acts and self.random.random()<.88:return {"action":"call"}
            if bet_action and strength>.8 and self.random.random()<.12:return bet_action
        else:  # GTO-like: blend value, pot odds, and late-position pressure.
            if (strength>.72 or (position and strength>.48 and self.random.random()<.35)) and (raise_action or bet_action): return raise_action or bet_action
            if "call" in acts and (odds<.25 or strength>.45):return {"action":"call"}
            if "fold" in acts and strength<.25:return {"action":"fold"}
        if "check" in acts:return {"action":"check"}
        if "call" in acts:return {"action":"call"}
        if "all_in" in acts and stack>0:return {"action":"all_in"}
        return {"action":"fold" if "fold" in acts else acts[0]}

    def _strength(self, own, board):
        try:
            cards=[parse_card(c) for c in own+board]
            if len(cards)>=5:return (evaluate(cards).category+1)/9
        except (ValueError,TypeError): pass
        ranks=[c[0] for c in own]
        pair=len(ranks)==2 and ranks[0]==ranks[1]
        high=sum(1 for r in ranks if r in "TJQKA")
        return .58 if pair else .20+.12*high

    def _raise(self, acts, legal):
        if "raise" in acts and legal.get("min_raise_to") is not None:return {"action":"raise","amount":legal["min_raise_to"]}
        return None

    def _bet(self, acts, legal):
        if "bet" in acts:
            amount=legal.get("big_blind",100)
            if legal.get("all_in_amount",0): amount=min(amount,legal["all_in_amount"])
            return {"action":"bet","amount":amount}
        return None
