from __future__ import annotations
from dataclasses import replace
from uuid import uuid4
import secrets
from .cards import Card, shuffled
from .models import *
from .actions import LegalActions
from .pots import build_pots
from .evaluator import evaluate

class DomainError(Exception):
    def __init__(self, code: str, message: str): self.code, self.message = code, message; super().__init__(message)

class PokerEngine:
    def __init__(self, rng=None, small_blind:int=50, big_blind:int=100, fixed_deck=None): self.rng=rng; self.small_blind=small_blind; self.big_blind=big_blind; self.fixed_deck=fixed_deck; self.state=GameState(); self._button_cursor=-1
    def add_player(self, player_id:str, seat:int, player_type:str, stack:int=10000):
        if any(p.seat==seat for p in self.state.players): raise DomainError("SEAT_OCCUPIED","seat occupied")
        self.state.players.append(Player(player_id,seat,player_type,stack)); self.state.players.sort(key=lambda p:p.seat)
    def remove_player(self, seat:int): self.state.players=[p for p in self.state.players if p.seat != seat]
    def start_hand(self) -> None:
        active=[p for p in self.state.players if p.stack>0]
        if len(active)<2: raise DomainError("GAME_NOT_STARTABLE","at least two players required")
        seats=[p.seat for p in active]
        if self.state.game_id is None: button = self.rng.choice(seats) if self.rng and hasattr(self.rng,"choice") else secrets.choice(seats)
        else:
            following=[s for s in range(self._button_cursor+1,9) if s in seats] + [s for s in range(0,self._button_cursor+1) if s in seats]
            button=following[0] if following else seats[0]
        self._button_cursor=button
        ordered=seats[seats.index(button):]+seats[:seats.index(button)]; sb=ordered[1%len(ordered)] if len(ordered)>2 else ordered[0]; bb=ordered[2%len(ordered)] if len(ordered)>2 else ordered[1]
        st=self.state; st.game_id=st.game_id or str(uuid4()); st.hand_id=str(uuid4()); st.game_status="RUNNING"; st.hand_stage=Stage.PRE_FLOP; st.button_seat=button; st.small_blind_seat=sb; st.big_blind_seat=bb; st.community_cards=[]; st.deck=list(self.fixed_deck) if self.fixed_deck is not None else shuffled(self.rng); st.burn_cards=[]; st.current_bet=self.big_blind; st.min_raise_increment=self.big_blind; st.action_history=[]; st.last_actions={}; st.last_result=None; st.pre_hand_stacks={p.seat:p.stack for p in active}
        for p in st.players:
            p.hole_cards=[]; p.street_committed=0; p.hand_committed=0; p.has_acted=False; p.raise_right_open=True; p.status=PlayerStatus.ACTIVE if p.stack>0 else PlayerStatus.OUT
        deal_order=[s for s in ordered[1:]+ordered[:1]]
        for _ in range(2):
            for seat in deal_order:
                p=self.player(seat)
                if p.status==PlayerStatus.ACTIVE: p.hole_cards.append(st.deck.pop())
        self._post_blind(sb,self.small_blind); self._post_blind(bb,self.big_blind); st.current_bet=self.big_blind; st.min_raise_increment=self.big_blind; st.acting_seat=self._next_seat(bb); self._bump()
    def _post_blind(self, seat:int, amount:int):
        p=self.player(seat); paid=min(amount,p.stack); p.stack-=paid; p.street_committed+=paid; p.hand_committed+=paid; p.status=PlayerStatus.ALL_IN if p.stack==0 else p.status
    def player(self, seat:int)->Player:
        try:return next(p for p in self.state.players if p.seat==seat)
        except StopIteration: raise DomainError("PLAYER_NOT_FOUND","player not found")
    def _next_seat(self, seat:int)->int|None:
        eligible=[p.seat for p in self.state.players if p.status==PlayerStatus.ACTIVE and p.stack>0]
        if not eligible:return None
        for i in range(1,9):
            s=(seat+i)%8
            if s in eligible:return s
        return None
    def legal_actions(self, seat:int)->LegalActions:
        p=self.player(seat); to_call=max(0,self.state.current_bet-p.street_committed); allin=p.street_committed+p.stack; acts=[]
        if p.status!=PlayerStatus.ACTIVE or self.state.acting_seat!=seat:return LegalActions(())
        if to_call==0: acts += ["check","fold"]
        else: acts += ["fold","call"]
        # A short stack may move all-in even when it cannot cover the call.
        # When it exactly covers the call, exposing all_in is also useful to
        # clients that distinguish the intent from a regular call.
        if p.stack>0: acts.append("all_in")
        if self.state.current_bet==0 and p.stack>0 and p.stack>=self.big_blind: acts.append("bet")
        min_to=self.state.current_bet+self.state.min_raise_increment; short=allin<min_to
        if self.state.current_bet>0 and p.raise_right_open and allin>=min_to: acts.append("raise")
        elif self.state.current_bet>0 and p.raise_right_open and allin>self.state.current_bet: acts.append("all_in")
        has_sized_action="raise" in acts or "bet" in acts
        sized_min=self.big_blind if "bet" in acts else min_to
        return LegalActions(tuple(dict.fromkeys(acts)),to_call,min(to_call,p.stack),sized_min if has_sized_action else None,allin if has_sized_action else None,allin,short)
    def act(self, seat:int, action:str, amount:int|None=None, reason:str|None=None):
        legal=self.legal_actions(seat)
        if action not in legal.actions: raise DomainError("INVALID_ACTION","action is not legal")
        p=self.player(seat); paid=0
        if action=="fold": p.status=PlayerStatus.FOLDED
        elif action=="check": pass
        elif action=="call": paid=min(p.stack,legal.to_call)
        elif action=="all_in": paid=p.stack
        elif action in ("bet","raise"):
            target=amount
            minimum = self.big_blind if action=="bet" else legal.min_raise_to
            if target is None or minimum is None or target<minimum or target>legal.max_raise_to: raise DomainError("AMOUNT_OUT_OF_RANGE","invalid total investment")
            paid=target-p.street_committed
        if paid:
            p.stack-=paid; p.street_committed+=paid; p.hand_committed+=paid
            if p.stack==0:p.status=PlayerStatus.ALL_IN
            if p.street_committed>self.state.current_bet:
                old_bet=self.state.current_bet; inc=p.street_committed-old_bet; full_raise=inc>=self.state.min_raise_increment; self.state.current_bet=p.street_committed
                if full_raise:
                    self.state.min_raise_increment=inc
                    for other in self.state.players:
                        if other.seat!=seat and other.status==PlayerStatus.ACTIVE: other.has_acted=False; other.raise_right_open=True
        p.has_acted=True; p.raise_right_open=False; record=ActionRecord(seat,action,paid,reason); self.state.action_history.append(record); self.state.last_actions[seat]=record; self._advance()
    def _advance(self):
        live=[p for p in self.state.players if p.status not in (PlayerStatus.FOLDED,PlayerStatus.OUT)]
        if len(live)==1: self._settle_fold(live[0]); return
        nxt=self._next_seat(self.state.acting_seat if self.state.acting_seat is not None else -1)
        active=[p for p in live if p.status==PlayerStatus.ACTIVE]
        round_done=not active or all(p.has_acted and p.street_committed==self.state.current_bet for p in active)
        if round_done:
            self._next_street(); return
        self.state.acting_seat=nxt; self._bump()
    def _next_street(self):
        st=self.state
        if st.hand_stage==Stage.PRE_FLOP: st.hand_stage=Stage.FLOP; st.burn_cards.append(st.deck.pop()); st.community_cards += [st.deck.pop() for _ in range(3)]
        elif st.hand_stage==Stage.FLOP: st.hand_stage=Stage.TURN; st.burn_cards.append(st.deck.pop()); st.community_cards.append(st.deck.pop())
        elif st.hand_stage==Stage.TURN: st.hand_stage=Stage.RIVER; st.burn_cards.append(st.deck.pop()); st.community_cards.append(st.deck.pop())
        else: self._settle_showdown(); return
        for p in st.players:p.street_committed=0;p.has_acted=False;p.raise_right_open=True
        st.current_bet=0; st.min_raise_increment=self.big_blind; st.acting_seat=self._next_seat(st.button_seat if st.button_seat is not None else -1); self._bump()
        if st.acting_seat is None:
            # When everybody is all-in, deal the remaining streets without
            # manufacturing an action request for a nonexistent actor.
            self._next_street()
    def _settle_fold(self,winner:Player):
        total=sum(p.hand_committed for p in self.state.players); winner.stack+=total
        for p in self.state.players:p.street_committed=0; p.hand_committed=0
        eliminated=self._mark_eliminated()
        award={"pot_index":0,"seat":winner.seat,"amount":total,"kind":"WIN"}
        self.state.last_result={"hand_id":self.state.hand_id,"went_to_showdown":False,"community_cards":[str(c) for c in self.state.community_cards],"pots":[{"index":0,"amount":total,"eligible_seats":[winner.seat],"winners":[award]}],"refunds":[],"reveals":[],"net_change":{str(p.seat):p.stack-self.state.pre_hand_stacks.get(p.seat,p.stack) for p in self.state.players},"eliminated_seats":eliminated}
        self.state.hand_stage=Stage.SETTLED; self.state.pots=[]; self.state.acting_seat=None; self._bump(); self._assert_chip_conservation()
    def _settle_showdown(self):
        st=self.state; st.hand_stage=Stage.SHOWDOWN; st.community_cards += []
        pots, refunds=build_pots({p.seat:p.hand_committed for p in st.players}, {p.seat for p in st.players if p.status==PlayerStatus.FOLDED})
        for seat,amount in refunds.items(): self.player(seat).stack+=amount
        awards=[]; reveals=[]
        for i,pot in enumerate(pots):
            candidates=[self.player(s) for s in pot.eligible_seats]; best=max(evaluate(p.hole_cards+st.community_cards) for p in candidates); winners=[p for p in candidates if evaluate(p.hole_cards+st.community_cards)==best]
            share, remainder=divmod(pot.amount,len(winners))
            for p in winners:p.stack+=share
            odd_chip_start=((st.button_seat if st.button_seat is not None else -1)+1)%8
            for p in sorted(winners,key=lambda p:((p.seat-odd_chip_start)%8)):
                extra=1 if remainder else 0; p.stack += extra; remainder=max(0,remainder-1); awards.append({"pot_index":i,"seat":p.seat,"amount":share+extra,"kind":"ODD_CHIP" if extra else ("SPLIT" if len(winners)>1 else "WIN")})
        ranks={8:"ROYAL_FLUSH",7:"STRAIGHT_FLUSH",6:"FOUR_OF_A_KIND",5:"FULL_HOUSE",4:"FLUSH",3:"STRAIGHT",2:"THREE_OF_A_KIND",1:"TWO_PAIR",0:"ONE_PAIR",-1:"HIGH_CARD"}
        for p in [x for x in st.players if x.status!=PlayerStatus.FOLDED and x.hole_cards]:
            value=evaluate(p.hole_cards+st.community_cards); reveals.append({"seat":p.seat,"hole_cards":[str(c) for c in p.hole_cards],"hand_rank":ranks[value.category],"hand_name":value.hand_name,"best_five":list(value.best_five)})
        for p in st.players:p.street_committed=0;p.hand_committed=0
        eliminated=self._mark_eliminated()
        st.pots=pots; st.last_result={"hand_id":st.hand_id,"went_to_showdown":True,"community_cards":[str(c) for c in st.community_cards],"reveals":reveals,"pots":[{"index":i,"amount":p.amount,"eligible_seats":list(p.eligible_seats),"winners":[a for a in awards if a["pot_index"]==i]} for i,p in enumerate(pots)],"refunds":[{"seat":s,"amount":a} for s,a in refunds.items()],"net_change":{str(p.seat):p.stack-st.pre_hand_stacks.get(p.seat,p.stack) for p in st.players},"eliminated_seats":eliminated}; st.hand_stage=Stage.SETTLED; st.acting_seat=None; self._bump(); self._assert_chip_conservation()
    def _mark_eliminated(self):
        eliminated=[]
        for p in self.state.players:
            if p.stack<=0: p.status=PlayerStatus.OUT; eliminated.append(p.seat)
        return eliminated
    def _assert_chip_conservation(self):
        expected=sum(self.state.pre_hand_stacks.values())
        actual=sum(p.stack for p in self.state.players)
        if actual!=expected: raise DomainError("INTERNAL_ERROR","chip conservation invariant failed")
    def _bump(self): self.state.state_version+=1
