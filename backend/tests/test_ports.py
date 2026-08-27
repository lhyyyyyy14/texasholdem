import sys
sys.path.insert(0,"backend")
from app.adapters.memory_repository import MemoryRepository
from app.domain.models import GameState
from app.application.ai_orchestrator import AiOrchestrator
from app.application.session_service import SessionService
from app.application.table_service import TableService

def test_memory_repository_isolates_snapshots():
    repo=MemoryRepository(); state=GameState(); repo.save("local",state); loaded=repo.load("local"); loaded.state_version=99
    assert repo.load("local").state_version==0

def test_session_service_and_orchestrator():
    table=TableService(); result=SessionService(table).create_or_resume(); assert result["table_id"]=="local"
    assert AiOrchestrator(10).bot("GTO",2).ai_type=="GTO"
