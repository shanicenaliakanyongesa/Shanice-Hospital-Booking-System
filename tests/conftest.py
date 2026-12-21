from collections.abc import Generator

import pytest
import asyncio
import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.session import get_db
from app.main import app


@pytest.fixture(scope="session")
def test_engine():
    url = get_settings().test_database_url
    assert url is not None
    engine = create_engine(url, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture
def db(test_engine) -> Generator[Session, None, None]:
    TestSession = sessionmaker(bind=test_engine, expire_on_commit=False)
    session = TestSession()
    yield session
    session.rollback()
    session.close()


@pytest.fixture(autouse=True)
def clean_test_data(test_engine):
    with test_engine.begin() as connection:
        connection.execute(text("TRUNCATE TABLE appointments, doctor_working_hours, patients, doctors CASCADE"))
    yield
    with test_engine.begin() as connection:
        connection.execute(text("TRUNCATE TABLE appointments, doctor_working_hours, patients, doctors CASCADE"))


@pytest.fixture
def client(db: Session):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    transport = httpx.ASGITransport(app=app)

    class SyncASGIClient:
        def _request(self, method: str, url: str, **kwargs):
            async def send():
                async with httpx.AsyncClient(transport=transport, base_url="http://test") as async_client:
                    return await async_client.request(method, url, **kwargs)
            return asyncio.run(send())

        def get(self, url: str, **kwargs):
            return self._request("GET", url, **kwargs)

        def post(self, url: str, **kwargs):
            return self._request("POST", url, **kwargs)

        def patch(self, url: str, **kwargs):
            return self._request("PATCH", url, **kwargs)

    yield SyncASGIClient()
    app.dependency_overrides.clear()
