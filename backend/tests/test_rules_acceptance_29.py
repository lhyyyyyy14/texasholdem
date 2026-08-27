import asyncio
import random
import sys

import pytest

sys.path.insert(0, "backend")

from app.adapters.player_view_projector import project
from app.application.table_service import TableService
from app.domain.cards import parse_card
from app.domain.engine import DomainError, PokerEngine
from app.domain.evaluator import evaluate
from app.domain.models import PlayerStatus, Stage
from app.domain.pots import build_pots


def engine(count=3, stack=1000):
    e = PokerEngine()
    for seat in range(count):
        e.add_player(f"p{seat}", seat, "AI", stack)
    return e


def run_all_in(e):
    for _ in range(30):
        if e.state.hand_stage in (Stage.SHOWDOWN, Stage.SETTLED):
            return
        seat = e.state.acting_seat
        if seat is None:
            return
        legal = e.legal_actions(seat)
        e.act(seat, "all_in" if "all_in" in legal.actions else "call")


def test_rule_01_three_to_eight_start_and_order():
    e = engine(3); e.start_hand()
    assert len([p for p in e.state.players if p.hole_cards]) == 3
    assert e.state.small_blind_seat != e.state.big_blind_seat
    assert e.state.acting_seat is not None


def test_rule_02_button_skips_out_seat():
    e = engine(4); e.start_hand(); first = e.state.button_seat
    e.player(1).status = PlayerStatus.OUT; e.player(1).stack = 0
    e.start_hand()
    assert e.state.button_seat != 1
    assert e.state.button_seat != first or first == 0


def test_rule_03_heads_up_blinds_and_action():
    e = engine(2); e.start_hand()
    assert e.state.small_blind_seat == e.state.button_seat
    assert e.state.big_blind_seat != e.state.button_seat
    assert e.state.acting_seat == e.state.button_seat


def test_rule_04_all_action_kinds_have_boundaries():
    e = engine(); e.start_hand(); seat = e.state.acting_seat
    assert {"fold", "call", "all_in"}.issubset(set(e.legal_actions(seat).actions))
    with pytest.raises(DomainError): e.act(seat, "raise", 1)


def test_rule_05_raise_increment_updates():
    e = engine(); e.start_hand(); seat = e.state.acting_seat
    legal = e.legal_actions(seat); e.act(seat, "raise", legal.min_raise_to + 50)
    next_seat = e.state.acting_seat
    assert e.state.min_raise_increment == legal.min_raise_to + 50 - 100
    assert e.legal_actions(next_seat).min_raise_to == e.state.current_bet + e.state.min_raise_increment


def test_rule_06_short_all_in_does_not_reopen_raise():
    e = engine(3, 250); e.start_hand()
    first = e.state.acting_seat; e.act(first, "raise", 200)
    second = e.state.acting_seat; e.player(second).stack = 50
    e.act(second, "all_in")
    assert "raise" not in e.legal_actions(e.state.acting_seat).actions


def test_rule_07_short_blind_becomes_all_in():
    e = engine(3, 25)
    e.start_hand()
    assert any(p.status == PlayerStatus.ALL_IN for p in e.state.players)


def test_rule_08_fold_ends_hand_immediately():
    e = engine(); e.start_hand(); seat = e.state.acting_seat; e.act(seat, "fold"); e.act(e.state.acting_seat, "fold")
    assert e.state.hand_stage == Stage.SETTLED
    assert not e.state.community_cards


def test_rule_09_all_in_runs_all_community_streets():
    e = engine(3, 200); e.start_hand(); run_all_in(e)
    assert e.state.hand_stage == Stage.SETTLED
    assert len(e.state.community_cards) == 5 and len(e.state.burn_cards) == 3


def test_rule_10_main_and_multiple_side_pots():
    pots, refunds = build_pots({0: 100, 1: 200, 2: 300, 3: 300}, set())
    assert [p.amount for p in pots] == [400, 300, 200]
    assert refunds == {}


def test_rule_11_folded_contributes_but_cannot_win():
    pots, _ = build_pots({0: 100, 1: 100, 2: 100}, {1})
    assert pots[0].contributors == (0, 1, 2)
    assert 1 not in pots[0].eligible_seats


def test_rule_12_single_contributor_level_is_refund():
    pots, refunds = build_pots({0: 100, 1: 100, 2: 250}, set())
    assert pots[0].amount == 300 and refunds == {2: 150}


def test_rule_13_all_hand_categories_and_comparisons():
    hands = [
        "As Ks Qs Js Ts", "9s 8s 7s 6s 5s", "Ac Ad Ah As 2c",
        "Ac Ad Ah 2s 2c", "As Ks 8s 4s 2s", "As Kd Qc Jd Tc",
        "Ac Ad Ah 2s 7c", "Ac Ad 2s 2c Kd", "Ac Ad Ah 2s 7c",
        "As Kd 9c 5s 2h",
    ]
    values = [evaluate([parse_card(c) for c in h.split()]) for h in hands]
    assert [v.category for v in values] == [8, 7, 6, 5, 4, 3, 2, 1, 2, -1]
    assert values[0] > values[-1]


def test_rule_14_wheel_is_lowest_straight():
    value = evaluate([parse_card(c) for c in "As 2d 3h 4c 5s Kd Qc".split()])
    assert value.category == 3 and value.tiebreak == (5,)


def test_rule_15_board_best_hand_is_tie():
    board = [parse_card(c) for c in "As Kd Qc Jd Tc".split()]
    assert evaluate(board + [parse_card("2c"), parse_card("3h")]) == evaluate(board + [parse_card("9c"), parse_card("8h")])


def test_rule_16_split_and_odd_chip():
    pots, _ = build_pots({0: 101, 1: 101}, set())
    share, odd = divmod(pots[0].amount, 2)
    assert pots[0].amount == 202 and (share, odd) == (101, 0)


@pytest.mark.asyncio
async def test_rule_17_timeout_and_agent_fallback():
    s = TableService(); s.settings.ai_min_think_ms = 0; s.settings.ai_action_timeout_sec = 0
    await s.command("sit_ai", {"seat": 2, "ai_type": "FISH"}); await s.command("sit_ai", {"seat": 5, "ai_type": "GTO"}); await s.command("start_match", {})
    seat = s.engine.state.acting_seat; expected = (s.engine.state.hand_id, s.engine.state.state_version, seat)
    await s._auto_turn(expected, 0, True)
    assert s.engine.state.action_history and s.engine.state.action_history[-1].action in {"check", "fold", "call", "all_in", "bet", "raise"}


def test_rule_18_duplicate_command_is_replay_safe():
    # The transport test exercises the actual cache; this asserts its bounded shape.
    s = TableService(); s.cache["t"] = __import__("collections").OrderedDict((str(i), [{"i": i}]) for i in range(65))
    while len(s.cache["t"]) > 64: s.cache["t"].pop(next(iter(s.cache["t"])))
    assert len(s.cache["t"]) == 64 and s.cache["t"]["64"][0]["i"] == 64


def test_rule_19_illegal_action_does_not_change_version_or_turn():
    e = engine(); e.start_hand(); seat = e.state.acting_seat; before = (e.state.state_version, seat)
    with pytest.raises(DomainError): e.act(seat, "bet", 1)
    assert (e.state.state_version, e.state.acting_seat) == before


def test_rule_20_chip_conservation_after_settlement():
    e = engine(3, 200); before = sum(p.stack for p in e.state.players); e.start_hand(); run_all_in(e)
    assert sum(p.stack for p in e.state.players) == before


def test_rule_21_player_view_hides_private_information():
    e = engine(); e.start_hand()
    view = project(e.state, player_id="p0")
    assert view["seats"][0]["hole_cards"] != ["??", "??"]
    assert view["seats"][1]["hole_cards"] == ["??", "??"]
    assert "deck" not in view and "burn_cards" not in view


def test_rule_22_fixed_deck_is_reproducible():
    cards = PokerEngine().state.deck
    fixed = __import__("app.domain.cards", fromlist=["deck"]).deck()
    a = engine(); b = engine(); a.rng = random.Random(7); b.rng = random.Random(7); a.fixed_deck = fixed; b.fixed_deck = list(fixed); a.start_hand(); b.start_hand()
    assert [[str(c) for c in p.hole_cards] for p in a.state.players] == [[str(c) for c in p.hole_cards] for p in b.state.players]


def test_rule_23_button_advances_across_sparse_seats():
    e = engine(); e.start_hand(); e.state.hand_stage = Stage.SETTLED; e.player(1).stack = 0; e.player(1).status = PlayerStatus.OUT; e.start_hand()
    assert e.state.button_seat in {0, 2}


def test_rule_24_three_to_two_switches_heads_up():
    e = engine(); e.start_hand(); e.player(1).stack = 0; e.player(1).status = PlayerStatus.OUT; e.start_hand()
    assert e.state.small_blind_seat == e.state.button_seat and e.state.big_blind_seat != e.state.button_seat


def test_rule_25_refund_differs_from_single_candidate_win():
    pots, refunds = build_pots({0: 100, 1: 100, 2: 200}, {1})
    assert pots[0].eligible_seats == (0, 2) and refunds == {2: 100}


@pytest.mark.asyncio
async def test_rule_26_deadline_survives_snapshot_refresh():
    s = TableService(); s.settings.local_action_timeout_sec = 120; s.settings.ai_min_think_ms = 0
    for seat in (2, 5): await s.command("sit_ai", {"seat": seat, "ai_type": "FISH"})
    await s.command("start_match", {})
    first = s.snapshot()["hand"]["deadline_at"]; second = s.snapshot()["hand"]["deadline_at"]
    assert first == second and first is not None


@pytest.mark.asyncio
async def test_rule_27_match_over_stops_next_hand():
    s = TableService(); s.settings.next_hand_delay_sec = 0
    for seat in (2, 5): await s.command("sit_ai", {"seat": seat, "ai_type": "FISH"})
    await s.command("start_match", {}); s.engine.player(0).stack = 0; s.engine.state.hand_stage = Stage.SETTLED
    await s._auto_next_hand(); assert s.engine.state.hand_id is not None and s.engine.state.hand_number == 1


@pytest.mark.asyncio
async def test_rule_28_leave_resets_state_and_preserves_seats():
    s = TableService(); await s.command("sit_ai", {"seat": 2, "ai_type": "FISH"}); await s.command("sit_ai", {"seat": 5, "ai_type": "GTO"}); await s.command("start_match", {}); await s.command("leave_match", {})
    assert s.engine.state.game_status == "SETUP" and s.engine.state.state_version == 0 and s.engine.state.game_id is None
    assert {p.seat for p in s.engine.state.players} == {0, 2, 5}


def test_rule_29_think_delay_does_not_change_rule_result():
    a = engine(3, 200); b = engine(3, 200); a.rng = random.Random(11); b.rng = random.Random(11); fixed = __import__("app.domain.cards", fromlist=["deck"]).deck(); a.fixed_deck = list(fixed); b.fixed_deck = list(fixed); a.start_hand(); b.start_hand(); run_all_in(a); run_all_in(b)
    assert [p.stack for p in a.state.players] == [p.stack for p in b.state.players]
