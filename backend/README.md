# AI Poker Arena backend

Python 3.12+, FastAPI and an in-memory Texas Hold'em table.

```powershell
cd backend
python -m pip install -e .
uvicorn app.main:app --host 0.0.0.0 --port 8000
pytest
```

For the V3 quality gate:

```powershell
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=90
python -m compileall app
docker compose build backend
```

Docker Desktop is required only for the container build/smoke gate; local development does not require Docker.

The MVP intentionally has one table (`local`), one local player, rule-based AI,
and optional DeepSeek AI. State is process-local and is not persisted across
restarts.

DeepSeek is optional. Copy `backend/.env.example` to `.env` in the repository
root or `backend/`, then set `DEEPSEEK_API_KEY` to enable `DS_MARSHAL`,
`DS_OUTLAW`, and `DS_PROSPECTOR`; the only model accepted is
`deepseek-v4-flash`. Optional settings are `DEEPSEEK_BASE_URL`,
`DEEPSEEK_TIMEOUT_SEC`, `DEEPSEEK_MAX_TOKENS`, `DEEPSEEK_MAX_RETRIES`, and
`DEEPSEEK_ENABLED`. Without a key, rule AI remains available and selecting a
DeepSeek seat returns `AI_PROVIDER_NOT_CONFIGURED`. Tests use an in-memory
Fake Client and do not call the external API.
