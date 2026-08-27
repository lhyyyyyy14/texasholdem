import sys
sys.path.insert(0,"backend")
from app.domain.cards import parse_card
from app.domain.evaluator import evaluate
from app.domain.engine import PokerEngine

def hand(text): return evaluate([parse_card(x) for x in text.split()])

def test_all_ten_hand_categories():
    cases={
        8:"As Ks Qs Js Ts 2c 3d", 7:"9s 8s 7s 6s 5s 2c 3d", 6:"As Ah Ad Ac 2d 3h 4c",
        5:"As Ah Ad Kc Kd 2s 3c", 4:"As Js 8s 4s 2s Kd Qc", 3:"As 2d 3h 4c 5s 9d Kc",
        2:"As Ah Ad Kc Qd 2s 3c", 1:"As Ah Kc Kd Qd 2s 3c", 0:"As Ah Kc Qd Jc 2s 3c", -1:"As Kd Qc Jc 9s 4h 2d",
    }
    assert {hand(text).category for text in cases.values()}==set(cases)

def test_category_tiebreaks_and_stable_best_five():
    assert hand("As Ah Kc Qd Jc 2s 3c") > hand("Ks Kh Qc Jd Tc 2s 3c")
    value=hand("As 2d 3h 4c 5s 9d Kc"); assert value.best_five==("As","2d","3h","4c","5s")

def test_complete_hand_reaches_settled_and_preserves_chips():
    e=PokerEngine(); [e.add_player(f"p{i}",i,"AI",10000) for i in range(3)]; e.start_hand()
    for _ in range(100):
        if e.state.hand_stage.value=="SETTLED": break
        legal=e.legal_actions(e.state.acting_seat)
        e.act(e.state.acting_seat,"call" if "call" in legal.actions else "check")
    assert e.state.hand_stage.value=="SETTLED"; assert len(e.state.community_cards)==5
    assert len(e.state.burn_cards)==3; assert sum(p.stack for p in e.state.players)==30000

def test_all_in_runout_has_no_action_request():
    e=PokerEngine(); [e.add_player(f"p{i}",i,"AI",200) for i in range(3)]; e.start_hand()
    for _ in range(30):
        if e.state.hand_stage.value=="SETTLED": break
        seat=e.state.acting_seat; assert seat is not None
        legal=e.legal_actions(seat); e.act(seat,"all_in" if "all_in" in legal.actions else "call")
    assert e.state.hand_stage.value=="SETTLED" and len(e.state.community_cards)==5
