from dataclasses import dataclass
import os
from pathlib import Path
from dotenv import load_dotenv

_backend_dir=Path(__file__).resolve().parents[1]
_repo_dir=_backend_dir.parent
load_dotenv(_repo_dir/".env", override=False)
load_dotenv(_backend_dir/".env", override=False)

@dataclass
class Settings:
    initial_stack:int=int(os.getenv("INITIAL_STACK","10000")); small_blind:int=int(os.getenv("SMALL_BLIND","50")); big_blind:int=int(os.getenv("BIG_BLIND","100")); min_players:int=3; max_players:int=8
    local_action_timeout_sec:int=int(os.getenv("LOCAL_ACTION_TIMEOUT_SEC","120")); ai_action_timeout_sec:float=float(os.getenv("AI_ACTION_TIMEOUT_SEC","3")); ai_min_think_ms:int=int(os.getenv("AI_MIN_THINK_MS","900")); next_hand_delay_sec:float=float(os.getenv("NEXT_HAND_DELAY_SEC","3"))
    deepseek_api_key:str|None=os.getenv("DEEPSEEK_API_KEY") or None
    deepseek_base_url:str=os.getenv("DEEPSEEK_BASE_URL","https://api.deepseek.com")
    deepseek_timeout_sec:float=float(os.getenv("DEEPSEEK_TIMEOUT_SEC","15"))
    deepseek_max_tokens:int=int(os.getenv("DEEPSEEK_MAX_TOKENS","128"))
    deepseek_max_retries:int=int(os.getenv("DEEPSEEK_MAX_RETRIES","1"))
    deepseek_enabled:bool=os.getenv("DEEPSEEK_ENABLED","auto").lower() not in {"0","false","no","off"}
    @property
    def deepseek_configured(self)->bool:
        return self.deepseek_enabled and bool(self.deepseek_api_key)
