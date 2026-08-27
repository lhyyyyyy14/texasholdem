import sys, uuid
sys.path.insert(0,"backend")
from app.transport.schemas import ClientMessage, ActionPayload, SitAiPayload

def test_each_command_has_typed_payload():
    mid=str(uuid.uuid4())
    assert isinstance(ClientMessage(message_id=mid,type="sit_ai",payload={"seat":2,"ai_type":"GTO"}).typed_payload(),SitAiPayload)
    action=ClientMessage(message_id=str(uuid.uuid4()),type="action",payload={"hand_id":"h","state_version":1,"action":"check"}).typed_payload()
    assert isinstance(action,ActionPayload) and action.amount is None
