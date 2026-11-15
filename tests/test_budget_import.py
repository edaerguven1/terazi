import copy
from collections import Counter

import pytest
from sqlalchemy import func, select
from turkmorfbench import veri

from benchmark_snapshot import content_hash, snapshot_questions
from experiments.butceli_olcum_hazirla import select_sample
from experiments.butceli_olcum_yukle import import_budget_manifest
from models import Benchmark, Question, Run
from morphology_data import convert_turkmorfbench_record, get_morphology_instruction


def sign(payload):
    payload.pop("manifest_sha256", None)
    payload["manifest_sha256"] = content_hash(payload)
    return payload


@pytest.fixture
def budget_manifests(db_session):
    parent_entries = []
    sample_entries = []
    for task_type in ("reading", "morphology"):
        source = Benchmark(name=f"Örneklem kaynağı {task_type}")
        db_session.add(source)
        db_session.flush()
        questions = []
        if task_type == "reading":
            for i in range(4):
                questions.append(
                    Question(
                        benchmark_id=source.id,
                        task_type=task_type,
                        source_id=f"reading:{i}",
                        passage=f"Bağımsız metin {i}",
                        question_text="Soru",
                        choices=["A metni", "B metni", "C metni", "D metni"],
                        expected_answer="B",
                    )
                )
        else:
            records = [
                row
                for row in veri.yukle(katman="cekirdek")
                if row["kova"] == "istisna_ozel_ad"
            ][:4]
            for record in records:
                source_id = f"turkmorfbench:3.8.0:cekirdek:{record['kimlik']}"
                item = convert_turkmorfbench_record(record, source_id)
                questions.append(
                    Question(
                        benchmark_id=source.id,
                        task_type=task_type,
                        source_id=source_id,
                        source_data=record,
                        question_text=get_morphology_instruction(item),
                        choices=list(item.choices),
                        expected_answer="ABCDE"[item.correct_index],
                    )
                )
        db_session.add_all(questions)
        db_session.flush()
        rows = [
            {
                "source_id": q.source_id,
                "group_sha256": content_hash(
                    q.passage if task_type == "reading" else q.source_data["govde"]
                ),
                "seen_in_development": i == 0,
            }
            for i, q in enumerate(questions)
        ]
        scope = {
            "benchmark_id": source.id,
            "task_type": task_type,
            "snapshot": snapshot_questions(questions),
            "questions": rows,
        }
        selected, quotas = select_sample(questions, scope, 2, 42)
        registry = {row["source_id"]: row for row in rows}
        sample_entries.append(
            {
                "source_benchmark_id": source.id,
                "task_type": task_type,
                "source_snapshot": scope["snapshot"],
                "sample_snapshot": snapshot_questions(selected),
                "selection_method": (
                    "uniform-passage-then-question-v1"
                    if task_type == "reading"
                    else "proportional-category-min-one-unique-stem-v1"
                ),
                "category_quotas": quotas,
                "choice_count_distribution": {
                    str(k): v
                    for k, v in Counter(len(q.choices) for q in selected).items()
                },
                "questions": [
                    {
                        "source_id": q.source_id,
                        "group_sha256": registry[q.source_id]["group_sha256"],
                    }
                    for q in selected
                ],
            }
        )
        parent_entries.append(scope)
    parent = sign({"benchmarks": parent_entries})
    manifest = sign(
        {
            "manifest_version": 1,
            "scope": "budgeted-subset-v1",
            "parent_manifest_sha256": parent["manifest_sha256"],
            "generation_method": "free-text-v1",
            "parser_rule": "single-letter-v1",
            "seed": 42,
            "benchmarks": sample_entries,
        }
    )
    return manifest, parent


def test_budget_import_is_idempotent_and_preserves_sources(
    db_session, budget_manifests
):
    manifest, parent = budget_manifests
    before = db_session.scalar(select(func.count(Run.id)))
    first = import_budget_manifest(db_session, manifest, parent)
    second = import_budget_manifest(db_session, manifest, parent)
    assert [(bid, kind) for bid, kind, _, _ in first] == [
        (bid, kind) for bid, kind, _, _ in second
    ]
    assert [(added, skipped) for _, _, added, skipped in first] == [(2, 0), (2, 0)]
    assert [(added, skipped) for _, _, added, skipped in second] == [(0, 2), (0, 2)]
    for entry in parent["benchmarks"]:
        questions = list(
            db_session.scalars(
                select(Question)
                .where(Question.benchmark_id == entry["benchmark_id"])
                .order_by(Question.id)
            )
        )
        assert snapshot_questions(questions) == entry["snapshot"]
    assert db_session.scalar(select(func.count(Run.id))) == before


def test_budget_import_rejects_changed_manifest(db_session, budget_manifests):
    manifest, parent = budget_manifests
    changed = copy.deepcopy(manifest)
    changed["benchmarks"][0]["questions"].reverse()
    with pytest.raises(ValueError, match="hash"):
        import_budget_manifest(db_session, changed, parent)


def test_budget_import_recomputes_selection_even_with_new_hash(
    db_session, budget_manifests
):
    manifest, parent = budget_manifests
    changed = copy.deepcopy(manifest)
    changed["benchmarks"][0]["questions"].reverse()
    sign(changed)
    with pytest.raises(ValueError, match="Soru seçimi"):
        import_budget_manifest(db_session, changed, parent)


def test_budget_import_rejects_changed_source(db_session, budget_manifests):
    manifest, parent = budget_manifests
    question = db_session.scalar(
        select(Question).where(
            Question.benchmark_id == parent["benchmarks"][0]["benchmark_id"]
        )
    )
    question.expected_answer = "D"
    db_session.flush()
    with pytest.raises(ValueError, match="Kaynak set"):
        import_budget_manifest(db_session, manifest, parent)


def test_budget_import_does_not_overwrite_changed_subset(db_session, budget_manifests):
    manifest, parent = budget_manifests
    results = import_budget_manifest(db_session, manifest, parent)
    question = db_session.scalar(
        select(Question).where(Question.benchmark_id == results[0][0])
    )
    question.expected_answer = "D"
    db_session.flush()
    with pytest.raises(ValueError, match="Mevcut altkümenin soruları"):
        import_budget_manifest(db_session, manifest, parent)
    assert question.expected_answer == "D"


def test_budget_import_resolves_moved_sources_without_editing_manifests(
    db_session, budget_manifests
):
    manifest, parent = budget_manifests
    original_manifests = copy.deepcopy((manifest, parent))
    for entry in parent["benchmarks"]:
        old = db_session.get(Benchmark, entry["benchmark_id"])
        replacement = Benchmark(name="Yeni kurulumdaki kaynak")
        db_session.add(replacement)
        db_session.flush()
        questions = db_session.scalars(
            select(Question).where(Question.benchmark_id == old.id)
        ).all()
        for question in questions:
            question.benchmark_id = replacement.id
        db_session.flush()
        # Eski numaralı kayıt artık kaynak değil; yalnızca benzer isim taşıyor.
        old.name = replacement.name
    db_session.flush()

    results = import_budget_manifest(db_session, manifest, parent)
    assert [(added, skipped) for _, _, added, skipped in results] == [(2, 0), (2, 0)]
    for (_, task_type, _, _), entry in zip(
        results, manifest["benchmarks"], strict=True
    ):
        assert task_type == entry["task_type"]
    assert (manifest, parent) == original_manifests


def test_budget_import_missing_source_does_not_leave_partial_subset(
    db_session, budget_manifests
):
    manifest, parent = budget_manifests
    second_source = parent["benchmarks"][1]["benchmark_id"]
    question = db_session.scalar(
        select(Question).where(Question.benchmark_id == second_source)
    )
    question.expected_answer = "gecersiz"
    db_session.flush()
    before = db_session.scalar(select(func.count(Benchmark.id)))
    with pytest.raises(ValueError, match="Kaynak set"):
        import_budget_manifest(db_session, manifest, parent)
    assert db_session.scalar(select(func.count(Benchmark.id))) == before
