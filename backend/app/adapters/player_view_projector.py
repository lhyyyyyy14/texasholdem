from __future__ import annotations
from datetime import datetime, timezone, timedelta
from ..domain.models import PlayerStatus
def now_iso(seconds=0): return (datetime.now(timezone.utc)+timedelta(seconds=seconds)).isoformat(timespec="milliseconds").replace("+00:00","Z")
def project(state, player_id="local-player", deadline_at=None, config=None):
    local=next((p for p in state.players if p.player_id==player_id),None); cfg=config or {}
    seats=[]
    for seat in range(8):
        p=next((x for x in state.players if x.seat==seat),None)
        if not p: seats.append({"seat":seat,"occupied":False,"player_id":None,"player_type":None,"ai_type":None,"display_name":None,"stack":0,"street_committed":0,"hand_committed":0,"status":"EMPTY","is_button":False,"is_small_blind":False,"is_big_blind":False,"is_acting":False,"hole_cards":None,"last_action":None}); continue
        visible=[str(c) for c in p.hole_cards] if p.player_id==player_id or state.hand_stage and state.hand_stage.value in ("SHOWDOWN","SETTLED") and p.status!=PlayerStatus.FOLDED else (["??","??"] if p.status not in (PlayerStatus.FOLDED,PlayerStatus.OUT) else None)
        if not p.hole_cards: visible=None
        last=state.last_actions.get(p.seat)
        seats.append({"seat":seat,"occupied":True,"player_id":p.player_id,"player_type":"LOCAL_HUMAN" if p.player_type=="LOCAL_HUMAN" else "AI","ai_type":p.player_type if p.player_type!="LOCAL_HUMAN" else None,"display_name":getattr(p,"display_name",p.player_id),"stack":p.stack,"street_committed":p.street_committed,"hand_committed":p.hand_committed,"status":("ELIMINATED" if p.status==PlayerStatus.OUT else p.status.value),"is_button":p.seat==state.button_seat,"is_small_blind":p.seat==state.small_blind_seat,"is_big_blind":p.seat==state.big_blind_seat,"is_acting":p.seat==state.acting_seat,"hole_cards":visible,"last_action":{"action":last.action,"amount":last.amount,"reason":last.reason} if last else None})
    la=state and (None if not local or state.acting_seat!=local.seat else state)
    legal=state and state.acting_seat==local.seat if local else False
    a=state and __import__('app.domain.engine',fromlist=['PokerEngine']) if False else None
    # caller supplies legal_actions on state for this projection
    legal_data=getattr(state,"_legal",None) if legal else None
    selfinfo={"seat":local.seat if local else 0,"player_id":player_id,"legal_actions":list(legal_data.actions) if legal_data else [],"to_call":legal_data.to_call if legal_data else 0,"call_amount":legal_data.call_amount if legal_data else 0,"min_raise_to":legal_data.min_raise_to or 0 if legal_data else 0,"max_raise_to":legal_data.max_raise_to or 0 if legal_data else 0,"short_all_in_only":legal_data.short_all_in_only if legal_data else False,"all_in_amount":legal_data.all_in_amount if legal_data else 0}
    table={"table_id":"local","match_status":state.game_status,"can_start":len([p for p in state.players if p.stack>0])>=cfg.get("min_players",3) and state.game_status=="SETUP","start_blocked_reason":None if state.game_status=="SETUP" and len(state.players)>=cfg.get("min_players",3) else ("NEED_MORE_PLAYERS" if state.game_status=="SETUP" else "MATCH_ALREADY_RUNNING"),"hand_number":getattr(state,"hand_number",0),"config":cfg}
    hand=None
    if state.hand_id: hand={"hand_id":state.hand_id,"stage":state.hand_stage.value,"community_cards":[str(c) for c in state.community_cards],"pots":[{"index":i,"amount":p.amount,"eligible_seats":list(p.eligible_seats)} for i,p in enumerate(state.pots)],"total_pot":sum(p.amount for p in state.pots) or sum(p.hand_committed for p in state.players),"current_bet":state.current_bet,"min_raise_increment":state.min_raise_increment,"button_seat":state.button_seat,"small_blind_seat":state.small_blind_seat,"big_blind_seat":state.big_blind_seat,"acting_seat":state.acting_seat,"deadline_at":deadline_at,"settlement_window":state.hand_stage.value=="SETTLED"}
    return {"table":table,"seats":seats,"hand":hand,"self":selfinfo}
