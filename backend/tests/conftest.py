"""PostgreSQL 集成测试：只在随机测试 schema 建表，不修改已有业务表。"""
import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

os.environ["MOCK_AI"] = "true"

from app.constants import DEMO_HOUSEHOLD_ID, DEMO_MEMBER_ID
from app.db import Base, get_db
from app.main import app
from app.models.core import Household, Member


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
    client.headers["Authorization"] = "Bearer dev-token-123"
    yield client
    client.close()
    app.dependency_overrides.clear()
