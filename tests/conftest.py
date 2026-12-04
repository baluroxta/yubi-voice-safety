"""Pytest fixtures providing isolated per-test SQLite DBs and HTTPX AsyncClient."""

from pathlib import Path
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.orm import sessionmaker

from src.config import Settings
from src.database.session import create_configured_engine, get_db, init_db
from src.evaluation.pipeline import EvaluationPipeline
from src.main import create_app
from src.policies.repository import PolicyRepository


@pytest.fixture
def test_env(tmp_path: Path):
    db_file = tmp_path / "test_yubi.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    settings = Settings(
        database_url=db_url,
        llm_enabled=False,
        llm_api_key="",
        seed_sample_data_on_startup=False,
        max_concurrent_evaluations=8,
    )
    engine = create_configured_engine(db_url)
    init_db(engine)
    session_factory = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    with session_factory() as db:
        PolicyRepository.ensure_default_policies(db)

    yield settings, engine, session_factory
    engine.dispose()


@pytest.fixture
def pipeline(test_env):
    settings, _engine, session_factory = test_env
    return EvaluationPipeline(settings=settings, session_factory=session_factory)


@pytest_asyncio.fixture
async def client(test_env):
    settings, _engine, session_factory = test_env
    app = create_app()
    app.state.pipeline = EvaluationPipeline(settings=settings, session_factory=session_factory)

    def _override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
