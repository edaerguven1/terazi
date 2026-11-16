import os

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine

import models  # noqa: F401 -- Tablo tanımlarını yükler.
from database import Base, database_url


def main() -> None:
    test_name = os.environ["TEST_DB_NAME"]

    if test_name != "terazi_test" or test_name == database_url.database:
        raise RuntimeError("Beklenen ayrı test veritabanı seçilmedi.")

    test_url = database_url.set(database=test_name)
    test_engine = create_engine(test_url)

    try:
        with test_engine.connect() as connection:
            context = MigrationContext.configure(connection)

            print("Veritabanı:", test_name)
            print("Alembic sürümü:", context.get_current_revision())

            differences = compare_metadata(context, Base.metadata)

            if differences:
                print("Şema farkları bulundu:")
                for difference in differences:
                    print(difference)
            else:
                print("Şema farkı yok.")
    finally:
        test_engine.dispose()


if __name__ == "__main__":
    main()
