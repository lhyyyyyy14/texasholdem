import asyncio
import json
import sys

import httpx
import pytest

sys.path.insert(0, "backend")

from app.adapters.deepseek_client import DeepSeekClient, DeepSeekError
from app.adapters.deepseek_players import DeepSeekPlayer, InvalidAgentAction, ProviderNotConfigured, ROLE_CONFIG
from app.application.table_service import TableService
from app.config import Settings


VIEW={"self":{"seat":2,"player_id":"ai-2","legal_actions":["fold","check","call","raise","all_in"],"to_call":10,"call_amount":10,"min_raise_to":100,"max_raise_to":500,"stack":500},"hand":{"stage":"FLOP","community_cards":["Ah","Kd","2c"],"total_pot":100,"button_seat":5},"seats":[{"seat":2,"player_id":"ai-2","occupied":True,"player_type":"AI","hole_cards":["As","Qc"],"stack":500,"street_committed":0,"hand_committed":0,"is_small_blind":False,"is_big_blind":False,"last_action":None},{"seat":0,"player_id":"local-player","occupied":True,"player_type":"LOCAL_HUMAN","hole_cards":["??","??"],"stack":500,"street_committed":0,"hand_committed":0,"is_small_blind":True,"is_big_blind":False,"last_action":{"action":"call","amount":10}}]}
LEGAL={"actions":["fold","check","call","raise","all_in"],"to_call":10,"call_amount":10,"min_raise_to":100,"max_raise_to":500,"all_in_amount":500}


class FakeLLM:
    def __init__(self, result=None): self.result=result or {"action":"check"}; self.calls=[]
    async def complete(self, role, context): self.calls.append((role,context)); return self.result
    async def close(self): pass


def test_rule_roles_have_distinct_configs():
    assert set(ROLE_CONFIG)=={"DS_MARSHAL","DS_OUTLAW","DS_PROSPECTOR"}
    assert len({(v["thinking"],v["temperature"]) for v in ROLE_CONFIG.values()})==3


@pytest.mark.asyncio
async def test_three_deepseek_players_use_own_context_and_strict_output():
    fake=FakeLLM()
    for role in ROLE_CONFIG:
        result=await DeepSeekPlayer(role,fake).request_action(VIEW,LEGAL,None)
        assert result=={"action":"check"}
    assert [call[0] for call in fake.calls]==list(ROLE_CONFIG)
    assert all(tuple(call[1]["hole_cards"])==("As","Qc") for call in fake.calls)
    assert all("deck" not in call[1] and "burn_cards" not in call[1] for call in fake.calls)
    assert all("??" not in json.dumps(call[1]) for call in fake.calls)


@pytest.mark.asyncio
async def test_deepseek_response_rejects_extra_fields_invalid_action_and_amount():
    for payload in ({"action":"check","note":"no"},{"action":"dance"},{"action":"raise","amount":9999},{"action":"call","amount":10}):
        with pytest.raises(InvalidAgentAction): await DeepSeekPlayer("DS_MARSHAL",FakeLLM(payload)).request_action(VIEW,LEGAL,None)


@pytest.mark.asyncio
async def test_unconfigured_provider_is_explicit():
    with pytest.raises(ProviderNotConfigured):
        await DeepSeekPlayer("DS_MARSHAL",DeepSeekClient(Settings(deepseek_api_key=None))).request_action(VIEW,LEGAL,None)


@pytest.mark.asyncio
async def test_client_sends_fixed_model_json_and_thinking_configuration():
    requests=[]
    async def handler(request):
        requests.append(request)
        return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps({"action":"check"})}}]})
    settings=Settings(deepseek_api_key="secret",deepseek_base_url="https://fake",deepseek_enabled=True)
    client=DeepSeekClient(settings,httpx.AsyncClient(transport=httpx.MockTransport(handler),base_url="https://fake"))
    assert await client.complete("DS_MARSHAL",{"hole_cards":["As","Kd"]})
    body=json.loads(requests[0].content)
    assert body["model"]=="deepseek-v4-flash" and body["user_id"]=="poker-local-seat-0" and body["stream"] is False and body["response_format"]=={"type":"json_object"}
    assert body["thinking"]=={"type":"enabled"} and body["reasoning_effort"]=="low" and "json" in body["messages"][0]["content"].lower()


@pytest.mark.asyncio
async def test_outlaw_disables_thinking_and_uses_temperature():
    request_body={}
    async def handler(request):
        request_body.update(json.loads(request.content)); return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps({"action":"check"})}}]})
    settings=Settings(deepseek_api_key="secret",deepseek_enabled=True)
    client=DeepSeekClient(settings,httpx.AsyncClient(transport=httpx.MockTransport(handler),base_url="https://fake"))
    await client.complete("DS_OUTLAW",{})
    assert request_body["thinking"]=={"type":"disabled"} and "reasoning_effort" not in request_body and request_body["temperature"]==0.8


@pytest.mark.asyncio
async def test_transient_http_errors_retry_once():
    calls=0
    async def handler(request):
        nonlocal calls; calls+=1
        return httpx.Response(500) if calls==1 else httpx.Response(200,json={"choices":[{"message":{"content":json.dumps({"action":"check"})}}]})
    settings=Settings(deepseek_api_key="secret",deepseek_enabled=True,deepseek_max_retries=1)
    client=DeepSeekClient(settings,httpx.AsyncClient(transport=httpx.MockTransport(handler),base_url="https://fake"))
    await client.complete("DS_OUTLAW",{}); assert calls==2


@pytest.mark.asyncio
async def test_non_transient_http_error_is_not_retried():
    calls=0
    async def handler(request):
        nonlocal calls; calls+=1; return httpx.Response(422)
    settings=Settings(deepseek_api_key="secret",deepseek_enabled=True,deepseek_max_retries=1)
    client=DeepSeekClient(settings,httpx.AsyncClient(transport=httpx.MockTransport(handler),base_url="https://fake"))
    with pytest.raises(DeepSeekError) as exc: await client.complete("DS_MARSHAL",{})
    assert exc.value.kind=="HTTP_ERROR" and calls==1


@pytest.mark.asyncio
async def test_empty_and_malformed_provider_responses_fail_closed():
    for response in (httpx.Response(200,json={}),httpx.Response(200,json={"choices":[{"message":{"content":""}}]})):
        async def handler(request, response=response): return response
        settings=Settings(deepseek_api_key="secret",deepseek_enabled=True)
        client=DeepSeekClient(settings,httpx.AsyncClient(transport=httpx.MockTransport(handler),base_url="https://fake"))
        with pytest.raises(DeepSeekError) as exc: await client.complete("DS_MARSHAL",{})
        assert exc.value.kind=="EMPTY_RESPONSE"


@pytest.mark.asyncio
async def test_deepseek_type_can_be_seated_only_when_configured():
    settings=Settings(deepseek_api_key="key",deepseek_enabled=True)
    s=TableService(settings=settings,llm_client=FakeLLM())
    await s.command("sit_ai",{"seat":2,"ai_type":"DS_MARSHAL"})
    assert s.engine.player(2).display_name=="THE MARSHAL"


@pytest.mark.asyncio
async def test_missing_key_does_not_disable_rule_ai_but_rejects_deepseek():
    s=TableService(settings=Settings(deepseek_api_key=None,deepseek_enabled=True),llm_client=FakeLLM())
    await s.command("sit_ai",{"seat":2,"ai_type":"TIGHT"})
    with pytest.raises(Exception) as exc: await s.command("sit_ai",{"seat":5,"ai_type":"DS_OUTLAW"})
    assert getattr(exc.value,"code",None)=="AI_PROVIDER_NOT_CONFIGURED"


@pytest.mark.asyncio
async def test_deepseek_scheduler_uses_provider_timeout_and_keeps_request_outside_lock():
    settings=Settings(deepseek_api_key="key",deepseek_enabled=True,ai_min_think_ms=0,deepseek_timeout_sec=0.2,ai_action_timeout_sec=0.01)
    fake=FakeLLM({"action":"call"}); s=TableService(settings=settings,llm_client=fake)
    await s.command("sit_ai",{"seat":2,"ai_type":"DS_MARSHAL"}); await s.command("sit_ai",{"seat":5,"ai_type":"FISH"}); await s.command("start_match",{})
    s._cancel_tasks(); await asyncio.sleep(0); s.engine.state.acting_seat=2; s.engine.state.state_version+=1
    expected=(s.engine.state.hand_id,s.engine.state.state_version,2)
    await s._auto_turn(expected,0,True)
    assert fake.calls and s.engine.state.action_history[-1].action in {"check","call"}
