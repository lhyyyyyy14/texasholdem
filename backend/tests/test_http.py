import sys
sys.path.insert(0, "backend")
import uuid
from fastapi.testclient import TestClient
from app.main import app, service

def test_session_and_ws_handshake():
    client=TestClient(app)
    response=client.post("/api/session",json={})
    assert response.status_code == 200
    token=response.json()["player_token"]
    assert client.post("/api/session",json={"player_token":token}).json()["resumed"] is True
    with client.websocket_connect(f"/ws/table/local?token={token}") as ws:
        hello=ws.receive_json(); state=ws.receive_json()
        assert hello["type"] == "hello" and hello["payload"]["resumed"] is True
        assert state["type"] == "state"

def test_bad_table_closes():
    client=TestClient(app)
    token=client.post("/api/session",json={}).json()["player_token"]
    try:
        with client.websocket_connect(f"/ws/table/nope?token={token}"): pass
    except Exception as exc:
        assert getattr(exc, "code", None) == 4004

def test_protocol_commands_and_idempotency():
    service.settings.ai_min_think_ms=0
    client=TestClient(app); token=client.post("/api/session",json={}).json()["player_token"]
    with client.websocket_connect(f"/ws/table/local?token={token}") as ws:
        ws.receive_json(); ws.receive_json()
        def send(kind,payload=None):
            mid=str(uuid.uuid4()); ws.send_json({"message_id":mid,"type":kind,"payload":payload or {}}); return mid
        send("leave_match"); assert ws.receive_json()["type"]=="state"
        send("sit_ai",{"seat":2,"ai_type":"TIGHT"}); assert ws.receive_json()["type"]=="state"
        send("sit_ai",{"seat":5,"ai_type":"GTO"}); assert ws.receive_json()["type"]=="state"
        start=send("start_match")
        frames=[ws.receive_json() for _ in range(4)]
        assert [x["type"] for x in frames][:2]==["state","event"]
        ws.send_json({"message_id":start,"type":"start_match","payload":{}})
        duplicate=[ws.receive_json() for _ in range(4)]
        assert duplicate[0]["type"]=="state"
        send("ping"); assert ws.receive_json()["type"]=="pong"
        send("unknown"); assert ws.receive_json()["payload"]["code"]=="UNKNOWN_COMMAND"
        ws.send_json({"type":"action","payload":{}})
        assert ws.receive_json()["payload"]["code"]=="INVALID_MESSAGE"

def test_invalid_json_and_rate_limit():
    client=TestClient(app); token=client.post("/api/session",json={}).json()["player_token"]
    with client.websocket_connect(f"/ws/table/local?token={token}") as ws:
        ws.receive_json(); ws.receive_json(); ws.send_text("not-json")
        assert ws.receive_json()["payload"]["code"]=="INVALID_MESSAGE"
        for _ in range(11): ws.send_json({"message_id":str(uuid.uuid4()),"type":"ping","payload":{}})
        responses=[ws.receive_json() for _ in range(11)]
        assert any(x["payload"].get("code")=="RATE_LIMITED" for x in responses)
