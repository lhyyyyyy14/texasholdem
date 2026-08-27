from __future__ import annotations
from datetime import datetime, timezone
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.websockets import WebSocketState
from .application.table_service import TableService
from .transport.schemas import SessionRequest, ClientMessage, SessionResponse
from .domain.engine import DomainError
from pydantic import ValidationError
import time
import json
import logging
from contextlib import asynccontextmanager
logger=logging.getLogger("luna.backend")
service=TableService()
@asynccontextmanager
async def lifespan(_app):
    yield
    await service.llm_client.close()
app=FastAPI(title="AI Poker Arena",lifespan=lifespan)
async def broadcast(kind,data):
    st=service.engine.state
    event_seq=None
    if kind in {"player_action","hand_started","community_dealt","pot_collected","showdown_revealed","pot_awarded","player_eliminated"}:
        st.event_seq+=1
        event_seq=st.event_seq
    for ws in tuple(service.connections.values()):
        try:
            await ws.send_json(envelope("state",service.snapshot()))
            if kind in {"player_action","hand_started","community_dealt","pot_collected","showdown_revealed","pot_awarded","player_eliminated"}:
                await ws.send_json(envelope("event",{"seq":event_seq,"kind":kind,"data":data}))
            elif kind=="hand_result":
                result=service.engine.state.last_result or {}; await ws.send_json(envelope("hand_result",{**result,"hand_number":service.engine.state.hand_number,"next_hand_at":service.next_hand_at}))
            elif kind=="match_over":
                await ws.send_json(envelope("match_over",data))
        except Exception:
            logger.exception("broadcast failed", extra={"table_id":"local","game_id":st.game_id,"hand_id":st.hand_id,"state_version":st.state_version})
service.broadcast=broadcast
def envelope(typ,payload=None,reply=None):
    s=service.engine.state
    return {"type":typ,"table_id":"local","game_id":s.game_id,"hand_id":s.hand_id,"state_version":s.state_version,"server_time":datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z"),"in_reply_to":reply,"payload":payload or {}}
@app.post("/api/session")
async def session(req:SessionRequest)->SessionResponse:
    token,resumed=service.session(req.player_token); return SessionResponse(player_token=token,player_id="local-player",table_id="local",resumed=resumed)
@app.websocket("/ws/table/{table_id}")
async def websocket(ws:WebSocket,table_id:str,token:str|None=None):
    if table_id!="local": await ws.close(code=4004); return
    if not token or token not in service.tokens: await ws.close(code=4001); return
    old=service.connections.get(token)
    if old and old.client_state==WebSocketState.CONNECTED:
        await old.close(code=4009)
    await ws.accept(); service.connections[token]=ws
    connected_once=getattr(service,"connected_once",set())
    resumed=token in connected_once or token in getattr(service,"resumed_tokens",set()) or old is not None
    connected_once.add(token); service.connected_once=connected_once
    getattr(service,"resumed_tokens",set()).discard(token)
    await ws.send_json(envelope("hello",{"player_id":"local-player","seat":0,"protocol_version":"1.0","resumed":resumed}))
    await ws.send_json(envelope("state",service.snapshot()))
    seen={}; command_times=[]
    try:
        while True:
            try:
                raw=json.loads(await ws.receive_text())
            except (json.JSONDecodeError,TypeError):
                await ws.send_json(envelope("error",{"code":"INVALID_MESSAGE","message":"invalid JSON command","state_version":service.engine.state.state_version,"retryable":False})); continue
            now=time.monotonic(); command_times=[t for t in command_times if now-t<1]
            if len(command_times)>=10:
                await ws.send_json(envelope("error",{"code":"RATE_LIMITED","message":"too many commands","state_version":service.engine.state.state_version,"retryable":True})); continue
            command_times.append(now)
            try:
                msg=ClientMessage.model_validate(raw); typed_payload=msg.typed_payload()
            except ValidationError:
                await ws.send_json(envelope("error",{"code":"INVALID_MESSAGE","message":"invalid command envelope","state_version":service.engine.state.state_version,"retryable":False},raw.get("message_id") if isinstance(raw,dict) else None)); continue
            token_cache=service.cache.setdefault(token,__import__('collections').OrderedDict())
            if msg.message_id in token_cache:
                for cached in token_cache[msg.message_id]: await ws.send_json(cached)
                continue
            try:
                kinds=await service.command(msg.type,typed_payload.model_dump() if typed_payload is not None else msg.payload)
                outs=[]
                for item in kinds:
                    kind,data=(item if isinstance(item,tuple) else (item,None))
                    if kind=="state": out=envelope("state",service.snapshot(),msg.message_id)
                    elif kind=="pong": out=envelope("pong",{"server_time":datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z")},msg.message_id)
                    elif kind=="hand_result":
                        result=service.engine.state.last_result or {"hand_id":service.engine.state.hand_id,"went_to_showdown":False,"community_cards":[],"reveals":[],"pots":[],"refunds":[],"net_change":{},"eliminated_seats":[]}
                        result={**result,"hand_number":service.engine.state.hand_number,"next_hand_at":service.next_hand_at}
                        out=envelope("hand_result",result,msg.message_id)
                    elif kind=="match_over": out=envelope("match_over",service.match_over_payload(),msg.message_id)
                    else:
                        event_kind=kind.split(":",1)[1] if ":" in kind else "player_action"
                        st=service.engine.state
                        data=data or {}
                        out=envelope("event",{"seq":st.event_seq+1,"kind":event_kind,"data":data},msg.message_id); st.event_seq+=1
                    await ws.send_json(out); outs.append(out)
                if outs: token_cache[msg.message_id]=outs
                if len(token_cache)>64: token_cache.pop(next(iter(token_cache)))
            except DomainError as ex:
                out=envelope("error",{"code":ex.code,"message":ex.message,"state_version":service.engine.state.state_version,"retryable":False},msg.message_id); await ws.send_json(out); token_cache[msg.message_id]=[out]
                if len(token_cache)>64: token_cache.pop(next(iter(token_cache)))
            except Exception:
                logger.exception("command handling failed", extra={"table_id":"local","game_id":service.engine.state.game_id,"hand_id":service.engine.state.hand_id,"state_version":service.engine.state.state_version,"message_id":msg.message_id})
                out=envelope("error",{"code":"INTERNAL_ERROR","message":"internal server error","state_version":service.engine.state.state_version,"retryable":True},msg.message_id); await ws.send_json(out); token_cache[msg.message_id]=[out]
    except WebSocketDisconnect:
        if service.connections.get(token) is ws: service.connections.pop(token,None)
