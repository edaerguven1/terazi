from sqlalchemy import text


def test_database_connection(db_engine):
    with db_engine.connect() as connection:
        database_name = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

    assert database_name == "terazi_test"
