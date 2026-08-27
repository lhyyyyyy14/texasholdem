import sys
sys.path.insert(0, "backend")
from app.domain.cards import parse_card
from app.domain.evaluator import evaluate
from app.domain.engine import PokerEngine, DomainError

def cards(text): return [parse_card(x) for x in text.split()]

def test_hand_ranking_and_wheel():
    assert evaluate(cards("As Ks Qs Js Ts 2c 3d")).category == 8
    assert evaluate(cards("As 2d 3h 4c 5s Kd Qc")).tiebreak == (5,)

def test_start_has_blinds_and_legal_action():
    e=PokerEngine(); e.add_player("p0",0,"LOCAL_HUMAN"); e.add_player("p1",1,"AI"); e.start_hand()
    assert e.state.current_bet == 100
    assert e.state.hand_stage.value == "PRE_FLOP"
    assert e.legal_actions(e.state.acting_seat).actions

def test_opening_bet_is_not_reported_as_raise():
    e=PokerEngine(); [e.add_player(f"p{i}",i,"AI",1000) for i in range(3)]
    e.start_hand()
    for p in e.state.players: p.street_committed=0; p.has_acted=False
    e.state.current_bet=0; e.state.acting_seat=0
    assert "bet" in e.legal_actions(0).actions
    assert "raise" not in e.legal_actions(0).actions

def test_opening_bet_exposes_valid_amount_boundaries():
    e=PokerEngine(); [e.add_player(f"p{i}",i,"AI",1000) for i in range(3)]
    e.start_hand()
    for p in e.state.players: p.street_committed=0; p.has_acted=False; p.raise_right_open=True
    e.state.current_bet=0; e.state.acting_seat=0
    legal=e.legal_actions(0)
    assert legal.min_raise_to==e.big_blind
    assert legal.max_raise_to==e.player(0).stack

def test_fold_settlement_reports_winner_and_amount():
    e=PokerEngine(); [e.add_player(f"p{i}",i,"AI",1000) for i in range(3)]
    e.start_hand()
    while e.state.hand_stage.value!="SETTLED": e.act(e.state.acting_seat,"fold")
    result=e.state.last_result
    assert result["went_to_showdown"] is False
    assert result["pots"][0]["amount"]>0
    assert result["pots"][0]["winners"][0]["amount"]==result["pots"][0]["amount"]

def test_illegal_action_does_not_change_version():
    e=PokerEngine(); e.add_player("p0",0,"LOCAL_HUMAN"); e.add_player("p1",1,"AI"); e.start_hand(); seat=e.state.acting_seat; version=e.state.state_version
    try: e.act(seat,"bet",1)
    except DomainError: pass
    assert e.state.state_version == version
