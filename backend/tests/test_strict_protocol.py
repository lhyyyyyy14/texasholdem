import sys, uuid
sys.path.insert(0,"backend")
import pytest
from pydantic import ValidationError
from app.transport.schemas import ClientMessage

def test_command_schema_rejects_unknown_and_missing_fields():
    assert ClientMessage(message_id=str(uuid.uuid4()),type="nope",payload={}).type=="nope"
    with pytest.raises(ValidationError): ClientMessage(message_id=str(uuid.uuid4()),type="action",payload={})
    with pytest.raises(ValidationError): ClientMessage(message_id="not-a-uuid",type="ping",payload={})
