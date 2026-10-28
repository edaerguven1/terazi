import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import models  # noqa: F401 -- Tablo tanımlarını metadata'ya kaydeder.
from database import Base, database_url, get_db
from main import app

test_database_name = os.environ["TEST_DB_NAME"]

if test_database_name != "terazi_test":
    raise RuntimeError("Testler yalnızca terazi_test üzerinde çalışabilir.")

if test_database_name == database_url.database:
    raise RuntimeError("Test ve uygulama veritabanları aynı olamaz.")

test_database_url = database_url.set(database=test_database_name)

test_engine = create_engine(test_database_url)


@pytest.fixture(scope="session")
def db_engine():
    Base.metadata.create_all(bind=test_engine)

    yield test_engine

    test_engine.dispose()


@pytest.fixture
def db_session(db_engine):
    with db_engine.connect() as connection:
        transaction = connection.begin()

        session = Session(
            bind=connection,
            join_transaction_mode="create_savepoint",
        )

        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
