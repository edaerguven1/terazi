"""Doğrulanmış bütçeli seçimi ayrı setlere yükler; model çağrısı yapmaz."""

import argparse
import json
from collections import Counter
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from benchmark_snapshot import content_hash, find_source_questions, snapshot_questions
from database import SessionLocal
from experiments.butceli_olcum_hazirla import select_sample
from models import Benchmark, Question

QUESTION_FIELDS = (
    "question_text",
    "expected_answer",
    "passage",
    "choices",
    "source_id",
    "task_type",
    "source_data",
)


def verify_hash(payload: dict) -> None:
    fields = {key: value for key, value in payload.items() if key != "manifest_sha256"}
    if payload.get("manifest_sha256") != content_hash(fields):
        raise ValueError("Seçim dosyasının hash'i eşleşmiyor.")


def import_budget_manifest(
    db: Session, manifest: dict, parent: dict
) -> list[tuple[int, str, int, int]]:
    """Transaction ve commit çağırana aittir; değişmiş mevcut set reddedilir."""
    verify_hash(manifest)
    verify_hash(parent)
    if (
        manifest.get("manifest_version") != 1
        or manifest.get("scope") != "budgeted-subset-v1"
        or manifest.get("parent_manifest_sha256") != parent["manifest_sha256"]
        or manifest.get("generation_method") != "free-text-v1"
        or manifest.get("parser_rule") != "single-letter-v1"
        or type(manifest.get("seed")) is not int
    ):
        raise ValueError("Desteklenmeyen seçim yöntemi veya ana kapsam.")

    entries = manifest["benchmarks"]
    if len(entries) != 2 or {entry["task_type"] for entry in entries} != {
        "reading",
        "morphology",
    }:
        raise ValueError("Bir okuma ve bir morfoloji altkümesi gerekli.")
    # Bu numaralar imzalı dosyaları birbirine bağlayan tarihsel kimliklerdir;
    # yerel veritabanındaki kaynak aşağıda içerik özetiyle bulunur.
    parent_entries = {entry["benchmark_id"]: entry for entry in parent["benchmarks"]}
    prepared = []
    # İki kaynak da doğrulanmadan yeni set eklenmez.
    for entry in entries:
        source_id = entry["source_benchmark_id"]
        scope = parent_entries.get(source_id)
        if scope is None or scope["task_type"] != entry["task_type"]:
            raise ValueError("Kaynak set ana kapsamda bulunamadı.")
        questions = find_source_questions(db, scope)
        size = entry["sample_snapshot"]["question_count"]
        selected, quotas = select_sample(questions, scope, size, manifest["seed"])
        registry = {item["source_id"]: item for item in scope["questions"]}
        expected_items = [
            {
                "source_id": q.source_id,
                "group_sha256": registry[q.source_id]["group_sha256"],
            }
            for q in selected
        ]
        choice_counts = {
            str(key): value
            for key, value in sorted(Counter(len(q.choices) for q in selected).items())
        }
        expected_method = (
            "uniform-passage-then-question-v1"
            if entry["task_type"] == "reading"
            else "proportional-category-min-one-unique-stem-v1"
        )
        if (
            entry["source_snapshot"] != scope["snapshot"]
            or entry["sample_snapshot"] != snapshot_questions(selected)
            or entry["questions"] != expected_items
            or entry["category_quotas"] != quotas
            or entry["choice_count_distribution"] != choice_counts
            or entry["selection_method"] != expected_method
        ):
            raise ValueError(
                "Soru seçimi sabit seed veya kaynak kayıtlarla eşleşmiyor."
            )
        prepared.append((entry, selected))

    results = []
    for entry, selected in prepared:
        title = (
            "Belebele Türkçe"
            if entry["task_type"] == "reading"
            else "TurkMorfBench 3.8.0"
        )
        name = (
            f"{title} — bütçeli ölçüm — {len(selected)} soru — seed {manifest['seed']}"
        )
        description = (
            "Geliştirmede görülen metin/gövdeler dışlandı; tam kaynak ölçümü değildir. "
            f"Seçim SHA-256: {manifest['manifest_sha256']}. "
            f"İstem SHA-256: {entry['sample_snapshot']['prompts_sha256']}."
        )
        benchmark = db.scalars(
            select(Benchmark).where(Benchmark.name == name).with_for_update()
        ).one_or_none()
        if benchmark is None:
            benchmark = Benchmark(name=name, description=description)
            db.add(benchmark)
            db.flush()
            db.add_all(
                Question(
                    benchmark_id=benchmark.id,
                    **{field: getattr(question, field) for field in QUESTION_FIELDS},
                )
                for question in selected
            )
            db.flush()
            inserted, skipped = len(selected), 0
        else:
            if benchmark.description != description:
                raise ValueError(
                    "Mevcut altkümenin seçim bilgileri farklı; üzerine yazılmaz."
                )
            inserted, skipped = 0, len(selected)
        existing = list(
            db.scalars(
                select(Question)
                .where(Question.benchmark_id == benchmark.id)
                .order_by(Question.id)
            )
        )
        if snapshot_questions(existing) != entry["sample_snapshot"]:
            raise ValueError("Mevcut altkümenin soruları seçim dosyasıyla eşleşmiyor.")
        results.append((benchmark.id, entry["task_type"], inserted, skipped))
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest", type=Path, default=Path("config/butceli-olcum-kapsami.json")
    )
    parser.add_argument(
        "--parent", type=Path, default=Path("config/olcum-kapsami.json")
    )
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    parent = json.loads(args.parent.read_text(encoding="utf-8"))
    with SessionLocal.begin() as db:
        results = import_budget_manifest(db, manifest, parent)
    for benchmark_id, task_type, inserted, skipped in results:
        print(
            f"Set ID: {benchmark_id} | Tür: {task_type} | "
            f"Eklenen: {inserted} | Atlanan: {skipped}"
        )
    print("Koşu oluşturulmadı; model çağrısı yapılmadı.")


if __name__ == "__main__":
    main()
