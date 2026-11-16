import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from database import database_url, get_db
from main import app
from models import Benchmark, Model, Question, Run

test_database_name = os.environ["TEST_DB_NAME"]

if test_database_name != "terazi_test":
    raise RuntimeError("Testler yalnızca terazi_test üzerinde çalışabilir.")

if test_database_name == database_url.database:
    raise RuntimeError("Test ve uygulama veritabanları aynı olamaz.")

test_database_url = database_url.set(database=test_database_name)
test_engine = create_engine(test_database_url)


@pytest.fixture(scope="session")
def db_engine():
    project_dir = Path(__file__).resolve().parent.parent

    config = Config(str(project_dir / "alembic.ini"))
    config.set_main_option(
        "script_location",
        str(project_dir / "migrations"),
    )
    config.attributes["skip_logging"] = True

    try:
        with test_engine.begin() as connection:
            actual_database = connection.execute(
                text("SELECT current_database()")
            ).scalar_one()

            if actual_database != "terazi_test":
                raise RuntimeError("Test bağlantısı yanlış veritabanına ait.")

            config.attributes["connection"] = connection
            command.upgrade(config, "head")

        yield test_engine
    finally:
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


@pytest.fixture
def session_factory(db_engine):
    with db_engine.connect() as connection:
        transaction = connection.begin()

        factory = sessionmaker(
            bind=connection,
            join_transaction_mode="create_savepoint",
        )

        try:
            yield factory
        finally:
            transaction.rollback()


def seed_question(factory):
    with factory.begin() as db:
        model = Model(
            name="Akış modeli",
            provider="aigency",
            assistant_id=16,
        )
        benchmark = Benchmark(name="Akış seti")

        db.add_all([model, benchmark])
        db.flush()

        question = Question(
            benchmark_id=benchmark.id,
            question_text="Başkent?",
            expected_answer="Ankara",
        )
        run = Run(
            model_id=model.id,
            benchmark_id=benchmark.id,
        )

        db.add_all([question, run])
        db.flush()

        return model.id, benchmark.id, run.id, question.id


@pytest.fixture
def question_ids(session_factory):
    return seed_question(session_factory)
