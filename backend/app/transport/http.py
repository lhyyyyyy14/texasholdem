from fastapi import APIRouter
from ..application.session_service import SessionService
from .schemas import SessionRequest
def router(session:SessionService)->APIRouter:
    api=APIRouter()
    @api.post("/api/session")
    async def create_session(req:SessionRequest): return session.create_or_resume(req.player_token)
    return api

