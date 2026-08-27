from pydantic import BaseModel, Field, model_validator, ConfigDict, StrictInt, StrictStr
from uuid import UUID
from typing import Literal
class SessionRequest(BaseModel): player_token:str|None=None
class SessionResponse(BaseModel): player_token:str; player_id:str; table_id:str; resumed:bool
class EmptyPayload(BaseModel): model_config=ConfigDict(extra="forbid")
class SitAiPayload(BaseModel): seat:StrictInt; ai_type:StrictStr
class RemoveSeatPayload(BaseModel): seat:StrictInt
class ActionPayload(BaseModel): hand_id:StrictStr; state_version:StrictInt; action:Literal["fold","check","call","bet","raise","all_in"]; amount:StrictInt|None=None
class ClientMessage(BaseModel):
    message_id:str=Field(min_length=1); type:str; payload:dict=Field(default_factory=dict)
    @model_validator(mode="after")
    def validate_command(self):
        try:
            if UUID(self.message_id).version != 4: raise ValueError("message_id must be UUID v4")
        except (ValueError, AttributeError): raise ValueError("message_id must be UUID v4")
        required={"sit_ai":{"seat","ai_type"},"remove_seat":{"seat"},"action":{"hand_id","state_version","action"}}
        # Unknown command types are valid envelopes; the application maps them
        # to the stable UNKNOWN_COMMAND domain error.
        missing=required.get(self.type,set())-self.payload.keys()
        if missing: raise ValueError("missing command fields")
        if self.type=="action" and self.payload.get("action") not in {"fold","check","call","bet","raise","all_in"}: raise ValueError("invalid action")
        return self
    def typed_payload(self):
        models={"sit_ai":SitAiPayload,"remove_seat":RemoveSeatPayload,"action":ActionPayload,"start_match":EmptyPayload,"pause":EmptyPayload,"resume":EmptyPayload,"next_hand":EmptyPayload,"leave_match":EmptyPayload,"resync":EmptyPayload,"ping":EmptyPayload}
        return models[self.type].model_validate(self.payload) if self.type in models else None
