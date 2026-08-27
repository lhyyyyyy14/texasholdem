import sys
sys.path.insert(0,"backend")
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from app.application.table_service import TableService
from app.domain.engine import DomainError
from app.main import app

async def configured():
    s=TableService(); await s.command("sit_ai",{"seat":2,"ai_type":"TIGHT"}); await s.command("sit_ai",{"seat":5,"ai_type":"FISH"}); await s.command("start_match",{}); return s

@pytest.mark.asyncio
async def test_all_ten_commands_and_lifecycle_errors():
    s=TableService(); assert await s.command("resync",{})==["state"]; assert await s.command("ping",{})==["pong"]
    with pytest.raises(DomainError) as ex: await s.command("start_match",{})
    assert ex.value.code=="NOT_ENOUGH_PLAYERS"
    with pytest.raises(DomainError) as ex: await s.command("remove_seat",{"seat":7})
    assert ex.value.code=="SEAT_EMPTY"
    with pytest.raises(DomainError) as ex: await s.command("remove_seat",{"seat":0})
    assert ex.value.code=="CANNOT_REMOVE_LOCAL_PLAYER"
    await s.command("sit_ai",{"seat":2,"ai_type":"TIGHT"}); await s.command("sit_ai",{"seat":5,"ai_type":"FISH"}); await s.command("start_match",{})
    with pytest.raises(DomainError) as ex: await s.command("start_match",{})
    assert ex.value.code=="MATCH_ALREADY_RUNNING"
    with pytest.raises(DomainError) as ex: await s.command("pause",{})
    assert ex.value.code=="PAUSE_NOT_ALLOWED_MID_HAND"
    with pytest.raises(DomainError) as ex: await s.command("next_hand",{})
    assert ex.value.code=="NOT_IN_SETTLEMENT_WINDOW"
    with pytest.raises(DomainError) as ex: await s.command("action",{"hand_id":"wrong","state_version":0,"action":"check"})
    assert ex.value.code in {"NOT_YOUR_TURN","HAND_MISMATCH"}
    await s.command("leave_match",{}); assert s.engine.state.game_status=="SETUP"

@pytest.mark.asyncio
async def test_action_version_and_hand_contract():
    s=await configured(); s._cancel_tasks(); s.engine.state.acting_seat=0
    with pytest.raises(DomainError) as ex: await s.command("action",{"hand_id":"wrong","state_version":s.engine.state.state_version,"action":"check"})
    assert ex.value.code=="HAND_MISMATCH"
    with pytest.raises(DomainError) as ex: await s.command("action",{"hand_id":s.engine.state.hand_id,"state_version":999,"action":"check"})
    assert ex.value.code=="STALE_STATE_VERSION"

def test_all_ws_close_codes():
    client=TestClient(app); token=client.post("/api/session",json={}).json()["player_token"]
    for path,code in [(f"/ws/table/local?token=bad",4001),(f"/ws/table/nope?token={token}",4004)]:
        with pytest.raises(Exception) as exc:
            with client.websocket_connect(path): pass
        assert getattr(exc.value,"code",None)==code
    with client.websocket_connect(f"/ws/table/local?token={token}") as first:
        first.receive_json(); first.receive_json()
        with client.websocket_connect(f"/ws/table/local?token={token}") as second:
            second.receive_json(); second.receive_json()
            with pytest.raises(WebSocketDisconnect) as exc: first.receive_json()
            assert exc.value.code==4009
