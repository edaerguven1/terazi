import os

from sqlalchemy import create_engine
import pytest

from database import database_url

test_database_name = os.environ["TEST_DB_NAME"]

if test_database_name != "terazi_test":
    raise RuntimeError("Testler yalnızca terazi_test üzerinde çalışabilir.")

if test_database_name == database_url.database:
    raise RuntimeError("Test ve uygulama veritabanları aynı olamaz.")

test_database_url = database_url.set(database=test_database_name)

test_engine = create_engine(test_database_url)

@pytest.fixture
def db_engine():
    return test_engine