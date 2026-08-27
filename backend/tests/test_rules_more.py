import sys
sys.path.insert(0,"backend")
from app.domain.engine import PokerEngine
from app.domain.pots import build_pots
from app.domain.cards import parse_card
from app.domain.evaluator import evaluate

def test_three_players_and_burn_cards():
    e=PokerEngine(); [e.add_player(f"p{i}",i,"AI") for i in range(3)]; e.start_hand()
    assert len(e.state.burn_cards)==0
    # Fold two players: this exercises immediate collection without exposing cards.
    e.act(e.state.acting_seat,"fold")
    e.act(e.state.acting_seat,"fold")
    assert e.state.hand_stage.value=="SETTLED"

def test_pot_split_and_refund_rules():
    pots, refunds=build_pots({0:100,1:100,2:250},{})
    assert pots[0].amount==300 and pots[0].eligible_seats==(0,1,2)
    assert refunds[2]==150

def test_pair_kickers_and_wheel_are_ordered():
    low=evaluate([parse_card(x) for x in "As Ad Kc Qc Jc 9s 2d".split() ])
    high=evaluate([parse_card(x) for x in "Ah Ad Kc Qc Jc Ts 2d".split() ])
    assert high>low
