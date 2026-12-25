"""PostgreSQL 集成测试：只在随机测试 schema 建表，不修改已有业务表。"""
import os
import uuid
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

os.environ["MOCK_AI"] = "true"
os.environ["JWT_SECRET_KEY"] = token_urlsafe(48)
os.environ["ALLOW_DEV_TOKEN"] = "false"

from app.constants import DEMO_HOUSEHOLD_ID, DEMO_MEMBER_ID
from app.db import Base, get_db
from app.main import app
from app.models.core import Household, Member
from app.models.auth import Account
from app.services.auth_service import issue_token, passwords

FIXTURE_PASSWORD_HASH = passwords.hash("Fixture-test-only-2026")


@pytest.fixture(autouse=True)
def private_photo_directory(tmp_path, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "photo_directory", str(tmp_path / "photos"))
    monkeypatch.setattr(settings, "vision_provider", "manual")
    monkeypatch.setattr(settings, "llm_provider", "disabled")
    monkeypatch.setattr(settings, "vision_input_price", None)
    monkeypatch.setattr(settings, "vision_output_price", None)


@pytest.fixture(scope="session")
def test_engine():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.fail("请设置 TEST_DATABASE_URL，测试使用真实 PostgreSQL，不使用 SQLite 替代")
    schema = "hometrace_test_" + uuid.uuid4().hex
    admin = create_engine(url)
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()
    with admin.begin() as connection:
        connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
    admin.dispose()


@pytest.fixture
def db(test_engine):
    connection = test_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False, autoflush=False)
    session.add(Household(id=DEMO_HOUSEHOLD_ID, name="测试家庭"))
    session.flush()
    session.add(Member(id=DEMO_MEMBER_ID, household_id=DEMO_HOUSEHOLD_ID, name="测试成员", is_owner=True))
    session.flush()
    account = Account(username="fixture_user", password_hash=FIXTURE_PASSWORD_HASH, member_id=DEMO_MEMBER_ID)
    session.add(account)
    session.flush()
    session.info["test_token"] = issue_token(session, account)["access_token"]
    session.commit()
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db):
    def override_db():
        try:
            yield db
        except Exception:
            db.rollback()
            raise

    app.dependency_overrides[get_db] = override_db
    # 不启动 lifespan：测试的独立 schema 已建表，也不灌入生产演示数据。
    client = TestClient(app)
    client.headers["Authorization"] = "Bearer " + db.info["test_token"]
    yield client
    client.close()
    app.dependency_overrides.clear()
