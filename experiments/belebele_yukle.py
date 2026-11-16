import json
from pathlib import Path

from huggingface_hub import hf_hub_download
from sqlalchemy import select

from benchmark_data import convert_belebele_record
from benchmark_import import import_reading_questions
from database import SessionLocal
from logging_config import configure_logging
from models import Benchmark

REVISION = "7899cdfa4e1e0d733fd77c848e2c273cb1d32be2"
BENCHMARK_NAME = f"Belebele tur_Latn {REVISION}"


def main() -> None:
    configure_logging()
    downloaded_path = hf_hub_download(
        repo_id="facebook/belebele",
        repo_type="dataset",
        filename="data/tur_Latn.jsonl",
        revision=REVISION,
    )

    with Path(downloaded_path).open(encoding="utf-8") as file:
        records = [json.loads(line) for line in file if line.strip()]

    questions = [
        convert_belebele_record(
            record,
            source_id=f"belebele:{REVISION}:tur_Latn:{index}",
        )
        for index, record in enumerate(records)
    ]

    with SessionLocal.begin() as db:
        statement = select(Benchmark).where(Benchmark.name == BENCHMARK_NAME)
        benchmark = db.scalars(statement).one_or_none()

        if benchmark is None:
            benchmark = Benchmark(
                name=BENCHMARK_NAME,
                description="Belebele Türkçe test bölümü. Lisans: CC BY-SA 4.0.",
            )
            db.add(benchmark)
            db.flush()

        benchmark_id = benchmark.id

        inserted, skipped = import_reading_questions(
            db=db,
            benchmark_id=benchmark_id,
            questions=questions,
        )

    print("Kıyaslama seti ID:", benchmark_id)
    print("Kaynak soru sayısı:", len(questions))
    print("Eklenen:", inserted)
    print("Atlanan:", skipped)


if __name__ == "__main__":
    main()
