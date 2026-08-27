from __future__ import annotations
import asyncio, logging, secrets
from uuid import uuid4
from collections import OrderedDict
from ..config import Settings
from ..domain.engine import PokerEngine, DomainError
from ..domain.models import PlayerStatus
from ..adapters.rule_bots import RuleBot
from ..adapters.deepseek_client import DeepSeekClient
from ..adapters.deepseek_players import DeepSeekPlayer, ProviderNotConfigured
from ..adapters.player_view_projector import project, now_iso

AI_NAMES={"TIGHT":"THE DEACON","MANIAC":"MAD DOG","FISH":"GREENHORN","GTO":"THE SURVEYOR","DS_MARSHAL":"THE MARSHAL","DS_OUTLAW":"THE OUTLAW","DS_PROSPECTOR":"THE PROSPECTOR"}
ROMANS=("I","II","III","IV","V","VI","VII")
logger=logging.getLogger("luna.table_service")
class TableService:
    def __init__(self, settings:Settings|None=None, llm_client=None):
        self.settings=settings or Settings(); self.llm_client=llm_client or DeepSeekClient(self.settings); self.engine=PokerEngine(small_blind=self.settings.small_blind,big_blind=self.settings.big_blind); self.engine.add_player("local-player",0,"LOCAL_HUMAN",self.settings.initial_stack); self.engine.player(0).display_name="YOU"
        self.tokens={}; self.resumed_tokens=set(); self.connections={}; self.cache:dict[str,OrderedDict[str,list[dict]]]={}; self.lock=asyncio.Lock(); self.deadline=None; self.next_hand_at=None; self.hand_number=0; self.tasks:set[asyncio.Task]=set(); self.broadcast=None
    def session(self, old=None):
        if old and old in self.tokens:
            self.resumed_tokens.add(old)
            return old,True
        token=str(uuid4()); self.tokens[token]="local-player"; self.cache.setdefault(token,OrderedDict()); return token,False
    def snapshot(self):
        st=self.engine.state; legal=self.engine.legal_actions(st.acting_seat) if st.acting_seat is not None else None; st._legal=legal
        cfg={"initial_stack":self.settings.initial_stack,"small_blind":self.settings.small_blind,"big_blind":self.settings.big_blind,"ante":0,"min_players":self.settings.min_players,"max_players":self.settings.max_players,"local_action_timeout_sec":self.settings.local_action_timeout_sec,"ai_action_timeout_sec":self.settings.ai_action_timeout_sec,"ai_min_think_ms":self.settings.ai_min_think_ms,"next_hand_delay_sec":self.settings.next_hand_delay_sec,"llm_action_timeout_sec":self.settings.deepseek_timeout_sec,"ai_capabilities":{"rule":["TIGHT","MANIAC","FISH","GTO"],"deepseek":{"configured":self.settings.deepseek_configured,"model":"deepseek-v4-flash","available_types":["DS_MARSHAL","DS_OUTLAW","DS_PROSPECTOR"]}}}
        view=project(st,config=cfg,deadline_at=self.deadline)
        if view.get("hand") is not None:
            view["hand"]["next_hand_at"]=self.next_hand_at
        return view
    def _schedule_turn(self):
        self._cancel_tasks()
        st=self.engine.state
        if st.hand_stage is not None and st.hand_stage.value=="SETTLED" and st.game_status=="RUNNING":
            self.deadline=None
            if self._is_match_over():
                self.next_hand_at=None
                return
            self.next_hand_at=now_iso(self.settings.next_hand_delay_sec)
            task=asyncio.create_task(self._auto_next_hand()); self.tasks.add(task); task.add_done_callback(self.tasks.discard); return
        self.next_hand_at=None
        if st.game_status!="RUNNING" or st.acting_seat is None:return
        expected=(st.hand_id,st.state_version,st.acting_seat)
        p=self.engine.player(st.acting_seat); is_deepseek=p.player_type.startswith("DS_"); delay=0 if is_deepseek else ((self.settings.ai_min_think_ms+p.seat*70)/1000 if p.player_type!="LOCAL_HUMAN" else self.settings.local_action_timeout_sec)
        deadline_delay=self.settings.deepseek_timeout_sec if is_deepseek else delay
        self.deadline=now_iso(deadline_delay) if deadline_delay else None
        if p.player_type=="LOCAL_HUMAN" and self.settings.local_action_timeout_sec==0:
            return
        task=asyncio.create_task(self._auto_turn(expected,delay,p.player_type!="LOCAL_HUMAN")); self.tasks.add(task); task.add_done_callback(self.tasks.discard)
    def _is_match_over(self):
        return self.engine.player(0).stack<=0 or len([p for p in self.engine.state.players if p.stack>0])<=1
    def match_over_payload(self):
        alive=[p for p in self.engine.state.players if p.stack>0]
        local=self.engine.player(0)
        return {"reason":"LOCAL_PLAYER_BUSTED" if local.stack<=0 else "ONLY_ONE_LEFT","champion_seat":alive[0].seat if len(alive)==1 else None,"local_player_rank":len(alive)+1 if local.stack<=0 else 1,"total_players":len(self.engine.state.players),"hands_played":self.engine.state.hand_number}
    def collected_total(self):
        return sum(p.get("amount",0) for p in (self.engine.state.last_result or {}).get("pots",[]))
    async def _auto_next_hand(self):
        try:
            await asyncio.sleep(self.settings.next_hand_delay_sec)
            async with self.lock:
                st=self.engine.state
                if st.game_status!="RUNNING" or st.hand_stage is None or st.hand_stage.value!="SETTLED": return
                if self.engine.player(0).stack<=0 or len([p for p in st.players if p.stack>0])<=1: return
                # Three players are required only to start a match. Once a
                # player is eliminated, the remaining two continue heads-up.
                if len([p for p in st.players if p.stack>0])<2: return
                self.engine.start_hand(); self.hand_number+=1; st.hand_number=self.hand_number
                self.next_hand_at=None
            await self._emit_change("hand_started",{})
            self._schedule_turn()
        except asyncio.CancelledError:return
    def _cancel_tasks(self):
        for task in tuple(self.tasks): task.cancel()
        self.tasks.clear()
    async def _auto_turn(self,expected,delay,is_ai):
        try:
            await asyncio.sleep(delay)
            async with self.lock:
                st=self.engine.state
                if (st.hand_id,st.state_version,st.acting_seat)!=expected or st.game_status!="RUNNING":return
                seat=st.acting_seat; legal=self.engine.legal_actions(seat); p=self.engine.player(seat); player_type=p.player_type
                ai_view=project(st,player_id=p.player_id,config={"min_players":self.settings.min_players})
            if is_ai:
                started=asyncio.get_running_loop().time()
                bot=DeepSeekPlayer(p.player_type,self.llm_client) if p.player_type.startswith("DS_") else RuleBot(p.player_type,seat)
                try:
                    legal_payload=dict(legal.__dict__); legal_payload["big_blind"]=self.settings.big_blind
                    action_timeout=self.settings.deepseek_timeout_sec if player_type.startswith("DS_") else self.settings.ai_action_timeout_sec
                    result=await asyncio.wait_for(bot.request_action(ai_view,legal_payload,None),timeout=action_timeout)
                    action=result.get("action"); amount=result.get("amount"); reason=None
                except asyncio.TimeoutError:
                    action="check" if "check" in legal.actions else "fold"; amount=None; reason="TIMEOUT"
                except ProviderNotConfigured:
                    action="check" if "check" in legal.actions else "fold"; amount=None; reason="AGENT_ERROR"
                except Exception:
                    action="check" if "check" in legal.actions else "fold"; amount=None; reason="AGENT_ERROR"
                if player_type.startswith("DS_"):
                    remaining=max(0,(self.settings.ai_min_think_ms+seat*70)/1000-(asyncio.get_running_loop().time()-started))
                    if remaining: await asyncio.sleep(remaining)
            else:
                action="check" if "check" in legal.actions else "fold"; amount=None; reason="TIMEOUT"
            async with self.lock:
                st=self.engine.state
                if (st.hand_id,st.state_version,st.acting_seat)!=expected or st.game_status!="RUNNING":return
                if action not in legal.actions: action="check" if "check" in legal.actions else "fold"; reason="INVALID_AGENT_ACTION"
                before_stage=st.hand_stage; before_community=len(st.community_cards)
                self.engine.act(seat,action,amount,reason); self.deadline=None
            await self._emit_change("player_action",{"seat":seat,"action":action,"amount":amount,"reason":reason})
            if len(self.engine.state.community_cards)>before_community:
                await self._emit_change("community_dealt",{"stage":self.engine.state.hand_stage.value,"cards":[str(c) for c in self.engine.state.community_cards[before_community:] ]})
            if self.engine.state.hand_stage is not None and self.engine.state.hand_stage.value=="SETTLED":
                if not self._is_match_over(): self.next_hand_at=now_iso(self.settings.next_hand_delay_sec)
                await self._emit_change("pot_collected",{"total_pot":self.collected_total()})
                if self.engine.state.last_result and self.engine.state.last_result.get("went_to_showdown"):
                    await self._emit_change("showdown_revealed",{"reveals":self.engine.state.last_result.get("reveals",[])})
                for award in (a for p in (self.engine.state.last_result or {}).get("pots",[]) for a in p.get("winners",[])):
                    await self._emit_change("pot_awarded",award)
                for eliminated in (self.engine.state.last_result or {}).get("eliminated_seats",[]): await self._emit_change("player_eliminated",{"seat":eliminated})
                await self._emit_change("hand_result",{})
                if self._is_match_over(): await self._emit_change("match_over",self.match_over_payload())
            self._schedule_turn()
        except (asyncio.CancelledError,asyncio.TimeoutError): return
        except Exception:
            logger.exception("automatic turn failed")
            return
    async def _emit_change(self,kind,data):
        if self.broadcast: await self.broadcast(kind,data)
    async def command(self,typ,payload):
        async with self.lock:
            e=self.engine; st=e.state
            if typ=="sit_ai":
                if st.game_status!="SETUP":raise DomainError("SEAT_LOCKED","match is running")
                seat=payload.get("seat"); ai=payload.get("ai_type")
                if not isinstance(seat,int) or not 1<=seat<=7:raise DomainError("INVALID_SEAT","invalid seat")
                if ai not in AI_NAMES:raise DomainError("INVALID_AI_TYPE","invalid AI type")
                if ai.startswith("DS_") and not self.settings.deepseek_configured: raise DomainError("AI_PROVIDER_NOT_CONFIGURED","DeepSeek provider is not configured")
                if any(p.seat==seat for p in e.state.players):raise DomainError("SEAT_OCCUPIED","seat occupied")
                same=sum(p.player_type==ai for p in e.state.players); suffix="" if same==0 else " "+ROMANS[min(same,len(ROMANS)-1)]
                e.add_player(f"ai-{seat}",seat,ai,self.settings.initial_stack); e.player(seat).display_name=AI_NAMES[ai]+suffix; e._bump(); return ["state"]
            if typ=="remove_seat":
                if st.game_status!="SETUP":raise DomainError("SEAT_LOCKED","match is running")
                seat=payload.get("seat"); p=next((p for p in e.state.players if p.seat==seat),None)
                if not p:raise DomainError("SEAT_EMPTY","seat is empty")
                if p.seat==0:raise DomainError("CANNOT_REMOVE_LOCAL_PLAYER","cannot remove local player")
                e.remove_player(seat); e._bump(); return ["state"]
            if typ=="start_match":
                if st.game_status!="SETUP":raise DomainError("MATCH_ALREADY_RUNNING","match already running")
                if len(e.state.players)<self.settings.min_players:raise DomainError("NOT_ENOUGH_PLAYERS","at least three players required")
                e.start_hand(); self.hand_number+=1; e.state.hand_number=self.hand_number; self._schedule_turn()
                postings=[{"seat":e.state.small_blind_seat,"amount":e.player(e.state.small_blind_seat).street_committed,"blind":"SB"},{"seat":e.state.big_blind_seat,"amount":e.player(e.state.big_blind_seat).street_committed,"blind":"BB"}]
                return ["state",("event:hand_started",{"hand_number":e.state.hand_number,"button_seat":e.state.button_seat}),("event:blinds_posted",{"postings":postings}),("event:hole_cards_dealt",{"order":[p.seat for p in e.state.players if p.hole_cards]})]
            if typ=="action":
                if st.game_status!="RUNNING":raise DomainError("MATCH_NOT_RUNNING","match is not running")
                if st.acting_seat!=0:raise DomainError("NOT_YOUR_TURN","not your turn")
                if payload.get("hand_id")!=st.hand_id:raise DomainError("HAND_MISMATCH","hand mismatch")
                if payload.get("state_version")!=st.state_version:raise DomainError("STALE_STATE_VERSION","stale state version")
                before_community=len(st.community_cards); requested_action=payload.get("action"); requested_amount=payload.get("amount")
                try: e.act(0,payload.get("action"),payload.get("amount"))
                except DomainError as ex:
                    mapped={"INVALID_ACTION":"ILLEGAL_ACTION","INVALID_AMOUNT":"AMOUNT_OUT_OF_RANGE"}.get(ex.code,ex.code)
                    raise DomainError(mapped,ex.message) from ex
                self.deadline=None
                result=["state",("event:player_action",{"seat":0,"action":requested_action,"amount":requested_amount,"reason":None})]
                if len(st.community_cards)>before_community: result.append(("event:community_dealt",{"stage":st.hand_stage.value,"cards":[str(c) for c in st.community_cards[before_community:]]}))
                if st.hand_stage and st.hand_stage.value=="SETTLED":
                    result.append(("event:pot_collected",{"total_pot":self.collected_total()}))
                    if st.last_result and st.last_result.get("went_to_showdown"): result.append(("event:showdown_revealed",{"reveals":st.last_result.get("reveals",[])}))
                    result.extend(("event:pot_awarded",a) for p in (st.last_result or {}).get("pots",[]) for a in p.get("winners",[]))
                    result.extend(("event:player_eliminated",{"seat":seat}) for seat in (st.last_result or {}).get("eliminated_seats",[]))
                    result.append("hand_result")
                    if self._is_match_over(): result.append("match_over")
                self._schedule_turn(); return result
            if typ=="pause":
                if st.game_status!="RUNNING":raise DomainError("MATCH_NOT_RUNNING","match is not running")
                if st.hand_stage is not None and st.hand_stage.value!="SETTLED":raise DomainError("PAUSE_NOT_ALLOWED_MID_HAND","cannot pause mid-hand")
                st.game_status="PAUSED"; e._bump(); self._cancel_tasks(); return ["state"]
            if typ=="resume":
                if st.game_status!="PAUSED":raise DomainError("MATCH_NOT_PAUSED","match is not paused")
                st.game_status="RUNNING"; e._bump(); self._schedule_turn(); return ["state"]
            if typ=="next_hand":
                if st.game_status!="RUNNING" or st.hand_stage is None or st.hand_stage.value!="SETTLED":raise DomainError("NOT_IN_SETTLEMENT_WINDOW","not in settlement window")
                if e.player(0).stack<=0 or len([p for p in st.players if p.stack>0])<=1: raise DomainError("MATCH_NOT_RUNNING","match is over")
                e.start_hand(); self.hand_number+=1; e.state.hand_number=self.hand_number; self.next_hand_at=None; self._schedule_turn(); return ["state"]
            if typ=="leave_match":
                self._cancel_tasks(); self.deadline=None; self.next_hand_at=None; self.cache={}
                for p in e.state.players:p.stack=self.settings.initial_stack;p.status=PlayerStatus.ACTIVE;p.hole_cards=[];p.street_committed=0;p.hand_committed=0;p.has_acted=False
                e.state.game_id=None;e.state.hand_id=None;e.state.hand_number=0;e.state.game_status="SETUP";e.state.hand_stage=None;e.state.deck=[];e.state.burn_cards=[];e.state.community_cards=[];e.state.pots=[];e.state.action_history=[];e.state.last_actions={};e.state.last_result=None;e.state.pre_hand_stacks={};e.state.button_seat=e.state.small_blind_seat=e.state.big_blind_seat=e.state.acting_seat=None;e.state.state_version=0;e.state.event_seq=0; return ["state"]
            if typ=="resync":return ["state"]
            if typ=="ping":return ["pong"]
            raise DomainError("UNKNOWN_COMMAND","unknown command")
