import sys, asyncio
sys.path.insert(0,"backend")
import pytest
from app.application.table_service import TableService
from app.adapters.rule_bots import RuleBot
from app.domain.engine import DomainError
from app.main import broadcast, service as global_service

@pytest.mark.asyncio
async def test_setup_lifecycle_and_all_commands():
    s=TableService(); s.settings.ai_min_think_ms=0; s.settings.next_hand_delay_sec=0; s.settings.local_action_timeout_sec=0
    assert s.snapshot()["table"]["can_start"] is False
    await s.command("sit_ai",{"seat":2,"ai_type":"TIGHT"})
    await s.command("sit_ai",{"seat":5,"ai_type":"MANIAC"})
    snap=s.snapshot(); assert snap["table"]["can_start"] is True; assert snap["seats"][2]["display_name"]=="THE DEACON"
    with pytest.raises(DomainError) as ex: await s.command("sit_ai",{"seat":2,"ai_type":"FISH"})
    assert ex.value.code=="SEAT_OCCUPIED"
    await s.command("start_match",{})
    assert s.engine.state.game_id and s.engine.state.hand_id
    with pytest.raises(DomainError): await s.command("sit_ai",{"seat":3,"ai_type":"FISH"})
    with pytest.raises(DomainError): await s.command("next_hand",{})
    await s.command("leave_match",{})
    assert s.engine.state.game_status=="SETUP" and s.engine.state.state_version==0 and s.engine.state.game_id is None

@pytest.mark.asyncio
async def test_pause_resume_and_validation_errors():
    s=TableService();
    for seat,kind in [(2,"FISH"),(5,"GTO")]: await s.command("sit_ai",{"seat":seat,"ai_type":kind})
    await s.command("start_match",{})
    with pytest.raises(DomainError) as ex: await s.command("pause",{})
    assert ex.value.code=="PAUSE_NOT_ALLOWED_MID_HAND"
    with pytest.raises(DomainError) as ex: await s.command("action",{"hand_id":"bad","state_version":0,"action":"check"})
    assert ex.value.code in {"NOT_YOUR_TURN","HAND_MISMATCH"}
    s.engine.state.hand_stage=__import__('app.domain.models',fromlist=['Stage']).Stage.SETTLED
    await s.command("pause",{}); await s.command("resume",{})
    await s.command("resync",{}); await s.command("ping",{})
    with pytest.raises(DomainError) as ex: await s.command("unknown",{})
    assert ex.value.code=="UNKNOWN_COMMAND"

@pytest.mark.asyncio
async def test_rule_bots_choose_only_legal_actions():
    legal={"actions":("fold","call","raise","all_in"),"to_call":10,"call_amount":10,"min_raise_to":100,"max_raise_to":500,"all_in_amount":500,"short_all_in_only":False}
    for kind in ("TIGHT","MANIAC","FISH","GTO"):
        result=await RuleBot(kind,1).request_action({},legal,None)
        assert result["action"] in legal["actions"]
    assert (await RuleBot("OTHER",1).request_action({}, {"actions":("check",)}, None))["action"]=="check"
    assert (await RuleBot("OTHER",1).request_action({}, {"actions":("fold",)}, None))["action"]=="fold"

@pytest.mark.asyncio
async def test_rule_bot_styles_have_statistically_different_tendencies():
    view={"self":{"seat":2},"hand":{"community_cards":[],"total_pot":100,"button_seat":5},"seats":[{"seat":2,"hole_cards":["2c","7d"],"stack":500}]}
    legal={"actions":("fold","call","bet","raise","all_in"),"call_amount":25,"min_raise_to":100,"max_raise_to":500,"all_in_amount":500,"big_blind":100}
    counts={}
    for kind in ("TIGHT","MANIAC","FISH","GTO"):
        bot=RuleBot(kind,17)
        results=[(await bot.request_action(view,legal,None))["action"] for _ in range(100)]
        counts[kind]={action:results.count(action) for action in set(results)}
    assert counts["FISH"].get("call",0)>counts["MANIAC"].get("call",0)
    assert counts["MANIAC"].get("raise",0)>counts["FISH"].get("raise",0)
    assert counts["TIGHT"].get("fold",0)>counts["FISH"].get("fold",0)

@pytest.mark.asyncio
async def test_auto_turn_and_session_cache_paths():
    s=TableService(); s.settings.ai_action_timeout_sec=1
    token,resumed=s.session(); assert resumed is False
    assert s.session(token)==(token,True); assert s.session("invalid")[1] is False
    await s.command("sit_ai",{"seat":2,"ai_type":"FISH"}); await s.command("sit_ai",{"seat":5,"ai_type":"GTO"}); await s.command("start_match",{})
    s.engine.state.acting_seat=2; s.engine.state.state_version+=1
    await s._auto_turn((s.engine.state.hand_id,s.engine.state.state_version,2),0,True)
    s.engine.state.game_status="RUNNING"; s.broadcast=lambda *args: asyncio.sleep(0)
    await s._emit_change("player_action",{})

@pytest.mark.asyncio
async def test_auto_turn_emits_settlement_events_and_next_hand():
    s=TableService(); s.settings.ai_min_think_ms=0; s.settings.next_hand_delay_sec=0
    await s.command("sit_ai",{"seat":2,"ai_type":"FISH"}); await s.command("sit_ai",{"seat":5,"ai_type":"GTO"}); await s.command("start_match",{})
    s._cancel_tasks(); s.engine.player(0).status=__import__('app.domain.models',fromlist=['PlayerStatus']).PlayerStatus.FOLDED; s.engine.player(5).status=__import__('app.domain.models',fromlist=['PlayerStatus']).PlayerStatus.FOLDED
    s.engine.state.acting_seat=2; s.engine.state.state_version+=1; expected=(s.engine.state.hand_id,s.engine.state.state_version,2); events=[]; s.broadcast=lambda kind,data: (events.append(kind) or asyncio.sleep(0))
    await s._auto_turn(expected,0,True)
    assert "hand_result" in events and s.engine.state.hand_stage.value=="SETTLED"
    assert s.next_hand_at is not None and s.snapshot()["hand"]["next_hand_at"]==s.next_hand_at
    s._cancel_tasks(); await s._auto_next_hand(); assert s.engine.state.hand_number==2

def test_engine_auto_runout_after_all_in():
    from app.domain.engine import PokerEngine
    e=PokerEngine(); [e.add_player(f"p{i}",i,"AI",200) for i in range(3)]; e.start_hand()
    for _ in range(20):
        if e.state.hand_stage.value in ("SHOWDOWN","SETTLED"): break
        seat=e.state.acting_seat
        if seat is None: break
        legal=e.legal_actions(seat)
        e.act(seat,"all_in" if "all_in" in legal.actions else ("call" if "call" in legal.actions else "check"))
    assert len(e.state.community_cards)==5 and len(e.state.burn_cards)==3
    assert sum(p.stack for p in e.state.players)==600

@pytest.mark.asyncio
async def test_broadcast_sends_authoritative_state_then_event():
    class Sink:
        def __init__(self): self.messages=[]
        async def send_json(self,message): self.messages.append(message)
    sink=Sink(); sink2=Sink(); old=dict(global_service.connections); global_service.connections={"test":sink,"test2":sink2}
    try:
        await broadcast("player_action",{"seat":0,"action":"check"})
        assert [m["type"] for m in sink.messages]==["state","event"]
        assert sink.messages[-1]["payload"]["seq"]==sink2.messages[-1]["payload"]["seq"]
        sink.messages.clear(); await broadcast("hand_result",{}); assert sink.messages[-1]["type"]=="hand_result"
        sink.messages.clear(); await broadcast("match_over",{"reason":"ONLY_ONE_LEFT"}); assert sink.messages[-1]["type"]=="match_over"
    finally: global_service.connections=old

@pytest.mark.asyncio
async def test_setup_to_match_over_and_leave_end_to_end():
    from app.config import Settings
    s=TableService(settings=Settings(initial_stack=200,ai_min_think_ms=0,ai_action_timeout_sec=.2,next_hand_delay_sec=.01,local_action_timeout_sec=0))
    await s.command("sit_ai",{"seat":2,"ai_type":"TIGHT"}); await s.command("sit_ai",{"seat":5,"ai_type":"FISH"}); await s.command("start_match",{})
    for _ in range(400):
        if s.engine.state.game_status!="RUNNING": break
        if s.engine.state.acting_seat==0:
            legal=s.engine.legal_actions(0); action="all_in" if "all_in" in legal.actions else ("call" if "call" in legal.actions else "check")
            await s.command("action",{"hand_id":s.engine.state.hand_id,"state_version":s.engine.state.state_version,"action":action})
        await asyncio.sleep(.005)
        if (s.engine.player(0).stack<=0 or len([p for p in s.engine.state.players if p.stack>0])<=1) and s.engine.state.hand_stage==__import__('app.domain.models',fromlist=['Stage']).Stage.SETTLED: break
    assert s.engine.player(0).stack<=0 or len([p for p in s.engine.state.players if p.stack>0])<=1
    await s.command("leave_match",{})
    assert s.engine.state.game_status=="SETUP" and s.engine.state.state_version==0 and {p.seat for p in s.engine.state.players}=={0,2,5}
