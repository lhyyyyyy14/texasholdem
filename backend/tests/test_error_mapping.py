import sys, uuid
sys.path.insert(0,"backend")
import pytest
from app.application.table_service import TableService
from app.transport.schemas import ClientMessage
from pydantic import ValidationError

@pytest.mark.asyncio
async def test_domain_errors_map_to_protocol_codes():
    s=TableService(); await s.command("sit_ai",{"seat":2,"ai_type":"TIGHT"}); await s.command("sit_ai",{"seat":5,"ai_type":"GTO"}); await s.command("start_match",{})
    s.engine.state.acting_seat=0; s.engine.state.current_bet=999
    with pytest.raises(Exception) as exc: await s.command("action",{"hand_id":s.engine.state.hand_id,"state_version":s.engine.state.state_version,"action":"check"})
    assert exc.value.code in {"ILLEGAL_ACTION","AMOUNT_OUT_OF_RANGE"}

def test_action_enum_is_strict():
    with pytest.raises(ValidationError): ClientMessage(message_id=str(uuid.uuid4()),type="action",payload={"hand_id":"h","state_version":1,"action":"betting"}).typed_payload()
