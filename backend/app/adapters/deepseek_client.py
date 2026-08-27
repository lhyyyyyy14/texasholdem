from __future__ import annotations
import asyncio
import json
import logging
from typing import Any
import httpx
from ..config import Settings

logger=logging.getLogger("luna.deepseek")


class DeepSeekError(Exception):
    def __init__(self, kind: str, status: int|None=None): self.kind,self.status=kind,status; super().__init__(kind)


class DeepSeekClient:
    MODEL="deepseek-v4-flash"
    ROLE_PROMPTS={
        "DS_MARSHAL":"Play disciplined, narrow pre-flop ranges and apply measured value pressure. Avoid marginal high-variance calls.",
        "DS_OUTLAW":"Play a wide, aggressive pressure strategy with controlled bluff frequency, while preserving legal folds and stack discipline.",
        "DS_PROSPECTOR":"Adapt to position, pot odds, effective stacks, and public action history; seek value and selectively exploit loose or tight opponents.",
    }
    def __init__(self, settings: Settings|None=None, client: httpx.AsyncClient|None=None):
        self.settings=settings or Settings(); self._client=client; self._owned=client is None

    async def _http(self)->httpx.AsyncClient:
        if self._client is None:
            self._client=httpx.AsyncClient(base_url=self.settings.deepseek_base_url.rstrip("/"), timeout=self.settings.deepseek_timeout_sec)
        return self._client

    async def complete(self, role: str, context: dict[str, Any]) -> str:
        if not self.settings.deepseek_configured: raise DeepSeekError("AI_PROVIDER_NOT_CONFIGURED")
        configs={"DS_MARSHAL":("enabled","low",0.2),"DS_OUTLAW":("disabled",None,0.8),"DS_PROSPECTOR":("enabled","high",0.3)}
        thinking,reasoning_effort,temperature=configs[role]
        system=(f"You are {role}, a Texas Hold'em player. {self.ROLE_PROMPTS[role]} Return JSON only, with no explanation. "
                "The JSON schema is {\"action\":\"check\",\"amount\":null}; action must be one of legal_actions. "
                "Use amount only for bet or raise. Never reveal or ask for hidden cards.")
        body={"model":self.MODEL,"user_id":f"poker-local-seat-{context.get('position',{}).get('seat',0)}","messages":[{"role":"system","content":system},{"role":"user","content":json.dumps(context,separators=(",",":"),ensure_ascii=True)}],"response_format":{"type":"json_object"},"stream":False,"temperature":temperature,"max_tokens":self.settings.deepseek_max_tokens,"thinking":{"type":thinking}}
        if reasoning_effort is not None: body["reasoning_effort"]=reasoning_effort
        client=await self._http(); attempts=0
        while True:
            try:
                response=await client.post("/chat/completions",headers={"Authorization":f"Bearer {self.settings.deepseek_api_key}"},json=body)
            except (httpx.TimeoutException,httpx.NetworkError) as exc:
                raise DeepSeekError("NETWORK_ERROR") from exc
            if response.status_code in {429,500,503} and attempts<self.settings.deepseek_max_retries:
                attempts+=1; await asyncio.sleep(0); continue
            if response.status_code<200 or response.status_code>=300: raise DeepSeekError("HTTP_ERROR",response.status_code)
            try:
                content=response.json()["choices"][0]["message"]["content"]
            except (ValueError,KeyError,IndexError,TypeError) as exc: raise DeepSeekError("EMPTY_RESPONSE") from exc
            if not isinstance(content,str) or not content.strip(): raise DeepSeekError("EMPTY_RESPONSE")
            return content

    async def close(self)->None:
        if self._client is not None and self._owned: await self._client.aclose()
        self._client=None
