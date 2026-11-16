import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from benchmark_import import import_morphology_records
from database import SessionLocal
from experiments.turkmorfbench_hazirla import build_payload
from logging_config import configure_logging
from models import Benchmark, Question
from question_prompts import build_question_prompt


def validate_manifest(payload: Any) -> dict[str, Any]:
    if (
        not isinstance(payload, dict)
        or payload.get("manifest_version") != 1
        or payload.get("package_version") != "3.8.0"
        or payload.get("scope") != "cekirdek"
        or payload.get("source_layer") != "cekirdek"
        or payload.get("record_count") != 1836
        or not isinstance(payload.get("items"), list)
        or len(payload["items"]) != 1836
    ):
        raise ValueError("Beklenen 3.8.0 çekirdek hazırlık dosyası gerekli.")

    try:
        records = [item["source_record"] for item in payload["items"]]
        rebuilt = build_payload(records, "3.8.0", "cekirdek")
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise ValueError("Hazırlık dosyasındaki kaynak kayıtları geçersiz.") from exc

    if payload != rebuilt:
        raise ValueError("Hazırlık dosyasının hash veya istem bilgileri eşleşmiyor.")

    return payload


def import_core_manifest(db: Session, payload: Any) -> tuple[int, int, int]:
    manifest = validate_manifest(payload)
    name = "TurkMorfBench 3.8.0 — çekirdek — harf seçmeli (1836 madde)"
    description = (
        "Çekirdek katmanın harf seçmeli uyarlaması; resmî olasılık protokolü değildir. "
        f"Kaynak SHA-256: {manifest['source_sha256']}. "
        f"İstem SHA-256: {manifest['prompts_sha256']}. "
        f"İstem sürümü: {manifest['prompt_version']}."
    )
    benchmark = db.scalars(
        select(Benchmark).where(Benchmark.name == name).with_for_update()
    ).one_or_none()

    if benchmark is None:
        benchmark = Benchmark(name=name, description=description)
        db.add(benchmark)
        db.flush()
    elif benchmark.description != description:
        raise ValueError(
            "Mevcut setin kaynak veya istem sürümü farklı; üzerine yazılmaz."
        )

    items = {item["source_id"]: item for item in manifest["items"]}
    existing = db.scalars(
        select(Question).where(Question.benchmark_id == benchmark.id)
    ).all()
    for question in existing:
        item = items.get(question.source_id)
        if (
            item is None
            or question.task_type != "morphology"
            or question.source_data != item["source_record"]
            or question.choices != item["source_record"]["secenek"]
            or question.expected_answer != item["expected"]
            or question.passage is not None
        ):
            raise ValueError(
                "Mevcut soru hazırlık dosyasıyla eşleşmiyor; yükleme durduruldu."
            )
        if build_question_prompt(question) != item["prompt"]:
            raise ValueError("Mevcut sorunun istemi hazırlık dosyasıyla eşleşmiyor.")

    inserted, skipped = import_morphology_records(
        db,
        benchmark.id,
        [item["source_record"] for item in manifest["items"]],
        package_version=manifest["package_version"],
    )
    return benchmark.id, inserted, skipped


def main() -> None:
    configure_logging()
    source = Path(__file__).with_name("turkmorfbench_cekirdek_istemleri.json")
    payload = json.loads(source.read_text(encoding="utf-8"))

    with SessionLocal.begin() as db:
        benchmark_id, inserted, skipped = import_core_manifest(db, payload)

    print("Kıyaslama seti ID:", benchmark_id)
    print("Kaynak madde sayısı:", payload["record_count"])
    print("Eklenen:", inserted)
    print("Atlanan:", skipped)
    print("Model çağrısı yapılmadı.")


if __name__ == "__main__":
    main()
