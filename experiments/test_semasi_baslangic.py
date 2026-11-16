import os
from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine

import models  # noqa: F401 -- Tablo tanımlarını yükler.
from database import Base, database_url


def main() -> None:
    test_name = os.environ["TEST_DB_NAME"]

    if test_name != "terazi_test" or test_name == database_url.database:
        raise RuntimeError("Beklenen ayrı test veritabanı seçilmedi.")

    project_dir = Path(__file__).resolve().parent.parent
    config = Config(str(project_dir / "alembic.ini"))
    config.set_main_option(
        "script_location",
        str(project_dir / "migrations"),
    )
    config.attributes["skip_logging"] = True

    test_engine = create_engine(database_url.set(database=test_name))

    try:
        with test_engine.begin() as connection:
            context = MigrationContext.configure(connection)

            if context.get_current_revision() is not None:
                raise RuntimeError("Alembic sürüm kaydı zaten mevcut.")

            if compare_metadata(context, Base.metadata):
                raise RuntimeError("Şema farklı; başlangıç kaydı yapılmadı.")

            config.attributes["connection"] = connection
            command.stamp(config, "4bc8a4a69e5c")

        print("Test veritabanının başlangıç sürümü kaydedildi.")
    finally:
        test_engine.dispose()


if __name__ == "__main__":
    main()
