import json
from pathlib import Path

from sqlalchemy import select

from benchmark_import import import_morphology_records
from database import SessionLocal
from logging_config import configure_logging
from models import Benchmark


def main() -> None:
    configure_logging()

    source = Path(__file__).with_name("turkmorfbench_ozel_ad_istemleri.json")
    payload = json.loads(source.read_text(encoding="utf-8"))
    package_version = payload["package_version"]
    records = [item["source_record"] for item in payload["items"][:4]]

    if len(records) != 4:
        raise ValueError("Deneme seti için dört madde gerekli.")

    name = (
        f"TurkMorfBench {package_version} — özel ad yönelme "
        "— bağlantı denemesi (4 madde)"
    )

    with SessionLocal.begin() as db:
        benchmark = db.scalars(
            select(Benchmark).where(Benchmark.name == name)
        ).one_or_none()

        if benchmark is None:
            benchmark = Benchmark(
                name=name,
                description=(
                    "Harf seçmeli uyarlamanın dört maddelik bağlantı "
                    "denemesi. Genel başarı ölçümü değildir."
                ),
            )
            db.add(benchmark)
            db.flush()

        inserted, skipped = import_morphology_records(
            db,
            benchmark.id,
            records,
            package_version=package_version,
        )
        benchmark_id = benchmark.id

    print("Deneme seti ID:", benchmark_id)
    print("Eklenen:", inserted)
    print("Atlanan:", skipped)


if __name__ == "__main__":
    main()
