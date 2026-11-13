"""Tam setleri değiştirmeden, bütçeli ölçümün soru listesini sabitler."""

import argparse
import json
import random
from collections import Counter
from fractions import Fraction
from pathlib import Path

from sqlalchemy import select

from benchmark_snapshot import content_hash, snapshot_questions
from database import SessionLocal
from models import Question


def allocate_quotas(counts: dict[str, int], size: int) -> dict[str, int]:
    if not counts or any(count <= 0 for count in counts.values()):
        raise ValueError("Kategori büyüklükleri pozitif olmalı.")
    if size < len(counts) or size > sum(counts.values()):
        raise ValueError("Örneklem bütün kategorileri kapsayacak büyüklükte olmalı.")

    targets = {
        name: Fraction(size * count, sum(counts.values()))
        for name, count in sorted(counts.items())
    }
    quotas = {name: max(1, int(target)) for name, target in targets.items()}
    while sum(quotas.values()) < size:
        name = max(
            (name for name in quotas if quotas[name] < counts[name]),
            key=lambda name: targets[name] - quotas[name],
        )
        quotas[name] += 1
    while sum(quotas.values()) > size:
        name = max(
            (name for name in quotas if quotas[name] > 1),
            key=lambda name: quotas[name] - targets[name],
        )
        quotas[name] -= 1
    return quotas


def select_sample(
    questions: list[Question],
    scope: dict,
    size: int,
    seed: int,
) -> tuple[list[Question], dict[str, int]]:
    if snapshot_questions(questions) != scope["snapshot"]:
        raise ValueError("Kaynak set sabitlenen kapsamla eşleşmiyor.")
    registry = {row["source_id"]: row for row in scope["questions"]}
    if len(registry) != len(questions) or set(registry) != {
        q.source_id for q in questions
    }:
        raise ValueError("Kaynak kimlikleri kapsamla eşleşmiyor.")
    eligible = sorted(
        [q for q in questions if not registry[q.source_id]["seen_in_development"]],
        key=lambda q: q.source_id,
    )
    rng = random.Random(seed)
    quotas = {}
    selected = []
    if scope["task_type"] == "reading":
        groups = {}
        for question in eligible:
            groups.setdefault(question.passage, []).append(question)
        if size <= 0 or len(groups) < size:
            raise ValueError("Yeterli sayıda farklı değerlendirme metni yok.")
        for passage in rng.sample(sorted(groups), size):
            selected.append(rng.choice(groups[passage]))
    elif scope["task_type"] == "morphology":
        categories = {}
        for question in eligible:
            categories.setdefault(question.source_data["kova"], []).append(question)
        quotas = allocate_quotas(
            {name: len(rows) for name, rows in categories.items()}, size
        )
        used_stems = set()
        # Az gövdeli kategoriler önce seçilir; aynı gövde tekrar alınmaz.
        for name in sorted(categories, key=lambda name: (len(categories[name]), name)):
            candidates = list(categories[name])
            rng.shuffle(candidates)
            added = 0
            for question in candidates:
                stem = question.source_data["govde"]
                if stem in used_stems:
                    continue
                selected.append(question)
                used_stems.add(stem)
                added += 1
                if added == quotas[name]:
                    break
            if added != quotas[name]:
                raise ValueError(f"Kategori için yeterli bağımsız gövde yok: {name}.")
    else:
        raise ValueError("Desteklenmeyen soru türü.")
    return sorted(selected, key=lambda q: q.source_id), quotas


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--scope", type=Path, default=Path("config/olcum-kapsami.json"))
    parser.add_argument(
        "--output", type=Path, default=Path("config/butceli-olcum-kapsami.json")
    )
    args = parser.parse_args()
    scope = json.loads(args.scope.read_text(encoding="utf-8"))
    original_hash = scope.pop("manifest_sha256")
    if content_hash(scope) != original_hash:
        raise ValueError("Ana kapsam dosyasının hash'i eşleşmiyor.")
    entries = []
    with SessionLocal() as db:
        for entry in scope["benchmarks"]:
            questions = list(
                db.scalars(
                    select(Question)
                    .where(Question.benchmark_id == entry["benchmark_id"])
                    .order_by(Question.id)
                )
            )
            selected, quotas = select_sample(questions, entry, args.size, args.seed)
            registry = {row["source_id"]: row for row in entry["questions"]}
            items = [
                {
                    "source_id": q.source_id,
                    "group_sha256": registry[q.source_id]["group_sha256"],
                }
                for q in selected
            ]
            entries.append(
                {
                    "source_benchmark_id": entry["benchmark_id"],
                    "task_type": entry["task_type"],
                    "source_snapshot": entry["snapshot"],
                    "sample_snapshot": snapshot_questions(selected),
                    "selection_method": (
                        "uniform-passage-then-question-v1"
                        if entry["task_type"] == "reading"
                        else "proportional-category-min-one-unique-stem-v1"
                    ),
                    "category_quotas": quotas,
                    "choice_count_distribution": dict(
                        sorted(Counter(len(q.choices) for q in selected).items())
                    ),
                    "questions": items,
                }
            )
            print(
                f"Kaynak set {entry['benchmark_id']}: {len(selected)} soru, "
                f"{len({row['group_sha256'] for row in items})} farklı grup."
            )
            if quotas:
                print("Kategori dağılımı:", quotas)
    payload = {
        "manifest_version": 1,
        "scope": "budgeted-subset-v1",
        "parent_manifest_sha256": original_hash,
        "seed": args.seed,
        "generation_method": "free-text-v1",
        "parser_rule": "single-letter-v1",
        "benchmarks": entries,
    }
    payload["manifest_sha256"] = content_hash(payload)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("Seçim dosyası:", args.output.resolve())
    print("Model çağrısı ve veritabanı değişikliği yapılmadı.")


if __name__ == "__main__":
    main()
