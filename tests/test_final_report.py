import json
from pathlib import Path

import pytest

from benchmark_snapshot import content_hash, snapshot_questions
from final_report import FINAL_PROTOCOL, _latest_runs_by_provider, is_final_candidate
from models import Answer, Benchmark, Model, Question, Run, Score
from run_validation import DEFAULT_RUN_SETTINGS


@pytest.fixture
def final_report_data(db_session, tmp_path, monkeypatch):
    benchmark = Benchmark(name="Taşınmış ve yeniden adlandırılmış set")
    db_session.add(benchmark)
    db_session.flush()
    questions = [
        Question(
            benchmark_id=benchmark.id,
            task_type="reading",
            source_id=f"portable:{index}",
            passage=f"Bağımsız metin {index}.",
            question_text="Doğru seçenek hangisi?",
            choices=["Bir", "İki", "Üç", "Dört"],
            expected_answer="B",
        )
        for index in range(100)
    ]
    db_session.add_all(questions)
    db_session.flush()
    snapshot = snapshot_questions(questions)
    runs = {}
    for provider, identity in [
        ("evren", {"model_identifier": "gemma-4-31b"}),
        ("aigency", {"assistant_id": 16}),
        ("llama_cpp", {"model_identifier": "erk-14b-q4_k_m"}),
    ]:
        model = Model(name=provider, provider=provider, **identity)
        db_session.add(model)
        db_session.flush()
        run = Run(
            model_id=model.id,
            benchmark_id=benchmark.id,
            status="completed",
            settings={**DEFAULT_RUN_SETTINGS, **snapshot},
        )
        db_session.add(run)
        db_session.flush()
        runs[provider] = run
        for question in questions:
            answer = Answer(run_id=run.id, question_id=question.id, response_text="B")
            db_session.add(answer)
            db_session.flush()
            db_session.add_all(
                Score(answer_id=answer.id, metric_name=metric, value=1.0)
                for metric in ("accuracy", "format_valid", "selection_extractable")
            )
    db_session.flush()

    manifest = {
        "benchmarks": [
            {"task_type": "reading", "sample_snapshot": snapshot},
            {
                "task_type": "morphology",
                "sample_snapshot": {
                    "source_sha256": "a" * 64,
                    "prompts_sha256": "b" * 64,
                    "question_count": 100,
                },
            },
        ]
    }
    manifest["manifest_sha256"] = content_hash(manifest)
    config = tmp_path / "config"
    config.mkdir()
    manifest_path = config / "butceli-olcum-kapsami.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr("main.BASE_DIR", tmp_path)
    return benchmark, questions, runs, snapshot, manifest_path


def test_final_report_endpoint_returns_stable_shape(client):
    response = client.get("/final-report")

    assert response.status_code == 200
    data = response.json()
    assert data["version"] == "final-report-v1"
    assert data["protocol"] == "final-choice-v3"
    assert [group["key"] for group in data["groups"]] == [
        "belebele",
        "turkmorfbench",
    ]
    assert set(data["totals"]) == {"benchmarks", "runs", "answers"}
    assert set(data["data_quality"]) == {
        "expected_answers",
        "recorded_answers",
        "selection_extractable_answers",
        "strict_format_valid_answers",
        "truncated_answers",
        "latency_measured_answers",
        "token_reported_answers",
        "finish_reason_recorded_answers",
    }
    assert data["methodology"]["bootstrap_repetitions"] == 2000


def test_final_candidate_requires_completed_shared_protocol():
    run = Run(
        model_id=1,
        benchmark_id=12,
        status="completed",
        settings={
            **FINAL_PROTOCOL,
            "generation_method": "free-text-v1",
        },
    )

    assert is_final_candidate(run)

    run.status = "failed"
    assert not is_final_candidate(run)

    run.status = "completed"
    run.settings = {**run.settings, "parser_rule": "single-letter-v1"}
    assert not is_final_candidate(run)


def test_credit_files_are_not_required_for_endpoint(client, monkeypatch):
    monkeypatch.setattr("main.BASE_DIR", Path("missing-project-root"))

    data = client.get("/final-report").json()

    assert data["credit"] is None


def test_final_report_finds_content_after_database_ids_and_name_change(
    client, final_report_data
):
    benchmark, _, runs, _, _ = final_report_data
    response = client.get("/final-report")
    assert response.status_code == 200, response.json()
    group = response.json()["groups"][0]
    assert group["benchmark_id"] == benchmark.id
    assert group["complete"] is True
    assert {row["run_id"] for row in group["runs"]} == {run.id for run in runs.values()}
    assert all(row["accuracy"] == 1.0 for row in group["runs"])
    assert len(group["comparisons"]) == 3
    assert response.json()["groups"][1]["benchmark_id"] is None


@pytest.mark.parametrize("field", ["source_sha256", "prompts_sha256"])
def test_final_report_ignores_newer_run_with_wrong_snapshot(
    db_session, final_report_data, field
):
    benchmark, _, runs, snapshot, _ = final_report_data
    original = runs["evren"]
    wrong = Run(
        model_id=original.model_id,
        benchmark_id=benchmark.id,
        status="completed",
        settings={**original.settings, field: "c" * 64},
    )
    db_session.add(wrong)
    db_session.flush()
    selected = _latest_runs_by_provider(db_session, snapshot)
    assert selected["evren"][0].id == original.id


def test_final_report_rejects_changed_question_content(
    client, db_session, final_report_data
):
    _, questions, _, _, _ = final_report_data
    questions[0].passage = "Kaynağı sonradan değiştirilmiş metin."
    db_session.flush()
    group = client.get("/final-report").json()["groups"][0]
    assert group["benchmark_id"] is None
    assert group["runs"] == []


def test_final_report_does_not_mix_duplicate_benchmark_records(
    db_session, final_report_data
):
    benchmark, questions, runs, snapshot, _ = final_report_data
    duplicate = Benchmark(name=benchmark.name)
    db_session.add(duplicate)
    db_session.flush()
    for question in questions:
        db_session.add(
            Question(
                benchmark_id=duplicate.id,
                task_type=question.task_type,
                source_id=question.source_id,
                passage=question.passage,
                question_text=question.question_text,
                choices=question.choices,
                expected_answer=question.expected_answer,
            )
        )
    db_session.add(
        Run(
            model_id=runs["evren"].model_id,
            benchmark_id=duplicate.id,
            status="completed",
            settings=dict(runs["evren"].settings),
        )
    )
    db_session.flush()
    selected = _latest_runs_by_provider(db_session, snapshot)
    assert {run.benchmark_id for run, _ in selected.values()} == {benchmark.id}
    assert set(selected) == {"evren", "aigency", "llama_cpp"}


@pytest.mark.parametrize("action", ["remove", "corrupt", "change_hash"])
def test_final_report_does_not_guess_when_manifest_is_invalid(
    client, final_report_data, action
):
    *_, path = final_report_data
    if action == "remove":
        path.unlink()
    elif action == "corrupt":
        path.write_text("not-json", encoding="utf-8")
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        data["manifest_sha256"] = "d" * 64
        path.write_text(json.dumps(data), encoding="utf-8")
    response = client.get("/final-report")
    assert response.status_code == 200
    assert response.json()["complete"] is False
    assert response.json()["totals"]["runs"] == 0
    assert "manifesti" in response.json()["notes"][0]
