from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from .cards import Card

class Stage(str, Enum): PRE_FLOP="PRE_FLOP"; FLOP="FLOP"; TURN="TURN"; RIVER="RIVER"; SHOWDOWN="SHOWDOWN"; SETTLED="SETTLED"
class PlayerStatus(str, Enum): ACTIVE="ACTIVE"; FOLDED="FOLDED"; ALL_IN="ALL_IN"; OUT="OUT"
@dataclass
class Player:
    player_id: str; seat: int; player_type: str; stack: int = 10000; hole_cards: list[Card] = field(default_factory=list)
    status: PlayerStatus = PlayerStatus.ACTIVE; street_committed: int = 0; hand_committed: int = 0; has_acted: bool = False; raise_right_open: bool = True
    display_name: str|None = None
@dataclass
class ActionRecord: seat:int; action:str; amount:int=0; reason:str|None=None
@dataclass
class GameState:
    game_id: str|None = None; hand_id: str|None = None; hand_number: int = 0; state_version: int = 0; game_status: str = "SETUP"; hand_stage: Stage|None = None
    button_seat: int|None = None; small_blind_seat: int|None = None; big_blind_seat: int|None = None; acting_seat: int|None = None
    players: list[Player] = field(default_factory=list); community_cards: list[Card] = field(default_factory=list); pots: list = field(default_factory=list)
    deck: list[Card] = field(default_factory=list); burn_cards: list[Card] = field(default_factory=list); current_bet:int=0; min_raise_increment:int=100
    action_history:list[ActionRecord] = field(default_factory=list); event_seq:int=0; last_result:dict|None=None; pre_hand_stacks:dict[int,int]=field(default_factory=dict)
    last_actions:dict[int, ActionRecord] = field(default_factory=dict)
