import copy

import pytest
from sqlalchemy import func, select

from benchmark_snapshot import snapshot_questions
from evaluation_report import get_run_resource_usage, summarize_run
from experiments.demo_yukle import (
    FINAL_RUNS,
    PROJECT_ROOT,
    import_recorded_run,
    read_recorded_run,
)
from models import Answer, Benchmark, Question, Run
from run_validation import DEFAULT_RUN_SETTINGS


@pytest.fixture
def recorded(db_session):
    benchmark = Benchmark(name="Demo seti")
    db_session.add(benchmark)
    db_session.flush()
    questions = [
        Question(
            benchmark_id=benchmark.id,
            source_id=f"demo:{index}",
            passage=f"Metin {index}",
            question_text="Hangisi?",
            choices=["Bir", "İki", "Üç", "Dört"],
            expected_answer="B",
        )
        for index in range(3)
    ]
    db_session.add_all(questions)
    db_session.flush()
    summary = {
        "settings": {**DEFAULT_RUN_SETTINGS, **snapshot_questions(questions)},
        "started_at": "2026-11-12T20:00:00+00:00",
        "finished_at": "2026-11-12T20:01:00+00:00",
        "results": {
            "total": 3,
            "correct": 2,
            "wrong": 0,
            "invalid": 1,
            "strict_format_valid": 1,
        },
    }
    rows = [
        {
            "source_id": f"demo:{index}",
            "response": response,
            "accuracy": accuracy,
            "finish_reason": "stop",
            "latency_seconds": "0.5",
            "prompt_tokens": tokens,
            "completion_tokens": tokens,
            "total_tokens": tokens,
        }
        for index, (response, accuracy, tokens) in enumerate(
            [("B", "1.0", "4"), ("B) İki", "1.0", "4"), ("bilmiyorum", "0.0", "")]
        )
    ]
    return benchmark.id, summary, rows


def test_import_rescores_answers_and_is_idempotent(db_session, recorded):
    benchmark_id, summary, rows = recorded

    run_id, inserted = import_recorded_run(
        db_session, benchmark_id, "evren", summary, rows
    )
    again = import_recorded_run(db_session, benchmark_id, "evren", summary, rows)

    assert inserted is True
    assert again == (run_id, False)
    assert summarize_run(db_session, run_id)["correct"] == 2
    resources = get_run_resource_usage(db_session, run_id)
    assert resources["run_duration_seconds"] == 60
    assert resources["token_reported_answers"] == 2
    count = select(func.count(Answer.id)).where(Answer.run_id == run_id)
    assert db_session.scalar(count) == 3


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda s, r: r[0].update(accuracy="0.0"), "puan"),
        (lambda s, r: s["results"].update(correct=3), "özet"),
        (lambda s, r: r.pop(), "kapsamıyor"),
        (lambda s, r: s["settings"].update(source_sha256="0" * 64), "içerik özeti"),
    ],
)
def test_import_rejects_inconsistent_records(db_session, recorded, change, message):
    benchmark_id, summary, rows = copy.deepcopy(recorded)
    change(summary, rows)

    with pytest.raises(ValueError, match=message):
        import_recorded_run(db_session, benchmark_id, "evren", summary, rows)


def test_import_creates_run_only_for_given_benchmark(db_session, recorded):
    benchmark_id, summary, rows = recorded
    run_id, _ = import_recorded_run(db_session, benchmark_id, "aigency", summary, rows)

    assert db_session.get(Run, run_id).benchmark_id == benchmark_id


@pytest.mark.parametrize(("run_id", "provider", "task_type"), FINAL_RUNS)
def test_published_files_agree_with_each_other(run_id, provider, task_type):
    summary, rows = read_recorded_run(PROJECT_ROOT / "results", run_id)

    assert summary["run_id"] == run_id
    assert summary["settings"].get("provider", "aigency") == provider
    assert (summary["settings"]["prompt_version"] == "reading-v1") == (
        task_type == "reading"
    )
    assert len(rows) == summary["results"]["total"] == 100
    assert sum(float(row["accuracy"]) for row in rows) == summary["results"]["correct"]
