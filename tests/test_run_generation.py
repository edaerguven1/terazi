from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from evaluation_runner import evaluate_run
from local_model_client import LocalModelClient
from models import Answer, Benchmark, Model, Question, QuestionExecution, Run, Score
from run_validation import RunConfigurationError, get_default_run_settings


@pytest.fixture
def local_api_data(db_session):
    model = Model(
        name="Yöntem seçimi test modeli",
        provider="llama_cpp",
        model_identifier="test-model",
    )
    benchmark = Benchmark(name="Yöntem seçimi test seti")
    db_session.add_all([model, benchmark])
    db_session.flush()
    question = Question(
        benchmark_id=benchmark.id,
        question_text="Türkiye'nin başkenti neresidir?",
        passage="Ankara, Türkiye'nin başkentidir.",
        choices=["İstanbul", "Ankara", "İzmir", "Bursa"],
        expected_answer="B",
    )
    db_session.add(question)
    db_session.flush()
    return model.id, benchmark.id, question.id


@pytest.mark.parametrize("method", ["free-text-v1", "grammar-choice-v1"])
def test_api_selected_generation_runs_and_preserves_retry_settings(
    client,
    db_session,
    local_api_data,
    monkeypatch,
    method,
):
    model_id, benchmark_id, _ = local_api_data
    response = client.post(
        "/runs",
        json={
            "model_id": model_id,
            "benchmark_id": benchmark_id,
            "generation_method": method,
        },
    )
    assert response.status_code == 201, response.json()
    assert response.json()["generation_method"] == method
    run_id = response.json()["id"]

    saved = db_session.get(Run, run_id)
    assert saved.settings["generation_method"] == method
    assert "model_sha256" not in saved.settings

    queued = client.post(f"/runs/{run_id}/enqueue")
    assert queued.status_code == 202, queued.json()
    assert queued.json()["generation_method"] == method

    factory = sessionmaker(
        bind=db_session.bind,
        join_transaction_mode="create_savepoint",
    )
    runtime_settings = {
        "model_sha256": "a" * 64,
        "chat_template_sha256": "b" * 64,
        "context_size": 2048,
    }
    model_client = LocalModelClient(
        "http://127.0.0.1:8081",
        "test-model",
        runtime_settings=runtime_settings,
    )
    calls = []

    def fake_ask(prompt, **kwargs):
        assert kwargs == ({"labels": "ABCD"} if method == "grammar-choice-v1" else {})
        calls.append(prompt)
        return {"message": "B"}

    monkeypatch.setattr(model_client, "ask", fake_ask)
    answer_ids = evaluate_run(factory, model_client)
    assert len(answer_ids) == len(calls) == 1

    with factory.begin() as db:
        run = db.get(Run, run_id)
        assert run.status == "completed"
        recorded_settings = dict(run.settings)
        assert recorded_settings["generation_method"] == method
        assert all(
            recorded_settings[name] == value for name, value in runtime_settings.items()
        )
        scores = db.scalars(select(Score).where(Score.answer_id == answer_ids[0])).all()
        assert {score.metric_name: score.value for score in scores} == {
            "accuracy": 1.0,
            "format_valid": 1.0,
            "selection_extractable": 1.0,
        }
        run.status = "failed"

    db_session.expire_all()
    retry = client.post(f"/runs/{run_id}/retry")
    assert retry.status_code == 202, retry.json()

    def unexpected_ask(*args, **kwargs):
        pytest.fail("Kayıtlı cevap yeniden sorulmamalı.")

    monkeypatch.setattr(model_client, "ask", unexpected_ask)
    assert evaluate_run(factory, model_client) == answer_ids
    with factory() as db:
        assert db.get(Run, run_id).settings == recorded_settings

    db_session.expire_all()
    assert client.get(f"/runs/{run_id}").json()["generation_method"] == method
    progress = client.get(f"/runs/{run_id}/progress")
    assert progress.status_code == 200
    assert progress.json()["generation_method"] == method


@pytest.mark.parametrize("method", ["unknown", "", 1])
def test_api_rejects_unknown_generation_method(
    client, db_session, local_api_data, method
):
    model_id, benchmark_id, _ = local_api_data
    response = client.post(
        "/runs",
        json={
            "model_id": model_id,
            "benchmark_id": benchmark_id,
            "generation_method": method,
        },
    )
    assert response.status_code == 422
    assert db_session.scalar(select(Run.id).where(Run.model_id == model_id)) is None


def test_api_rejects_grammar_for_aigency(client, db_session, local_api_data):
    model_id, benchmark_id, _ = local_api_data
    model = db_session.get(Model, model_id)
    model.provider = "aigency"
    model.assistant_id = 16
    db_session.flush()

    response = client.post(
        "/runs",
        json={
            "model_id": model_id,
            "benchmark_id": benchmark_id,
            "generation_method": "grammar-choice-v1",
        },
    )
    assert response.status_code == 422
    assert "sağlayıcı" in response.json()["detail"]
    assert db_session.scalar(select(Run.id).where(Run.model_id == model_id)) is None


def test_enqueue_rejects_injected_unsupported_method(
    client, db_session, local_api_data
):
    model_id, benchmark_id, _ = local_api_data
    model = db_session.get(Model, model_id)
    model.provider = "aigency"
    model.assistant_id = 16
    db_session.flush()
    run = Run(model_id=model_id, benchmark_id=benchmark_id)
    run.settings = get_default_run_settings(db_session, run) | {
        "generation_method": "grammar-choice-v1"
    }
    db_session.add(run)
    db_session.flush()

    response = client.post(f"/runs/{run.id}/enqueue")
    assert response.status_code == 409
    assert "sağlayıcı" in response.json()["detail"]
    assert run.status == "pending"


@pytest.mark.parametrize("state", ["started", "answered", "partial_metadata"])
def test_existing_run_cannot_gain_missing_runtime_metadata(
    db_session,
    local_api_data,
    monkeypatch,
    state,
):
    model_id, benchmark_id, question_id = local_api_data
    run = Run(model_id=model_id, benchmark_id=benchmark_id, status="failed")
    run.settings = get_default_run_settings(db_session, run) | {
        "generation_method": "grammar-choice-v1"
    }
    if state == "started":
        run.started_at = datetime.now(UTC)
    elif state == "partial_metadata":
        run.settings = dict(run.settings) | {"model_sha256": "a" * 64}
    db_session.add(run)
    db_session.flush()
    run_id = run.id
    recorded_settings = dict(run.settings)
    if state == "answered":
        db_session.add(
            Answer(run_id=run_id, question_id=question_id, response_text="B")
        )
        db_session.flush()

    model_client = LocalModelClient(
        "http://127.0.0.1:8081",
        "test-model",
        runtime_settings={
            "model_sha256": "a" * 64,
            "chat_template_sha256": "b" * 64,
            "context_size": 2048,
        },
    )

    def unexpected_ask(*args, **kwargs):
        pytest.fail("Yöntem geçmişi eksik koşuya model çağrısı yapılmamalı.")

    monkeypatch.setattr(model_client, "ask", unexpected_ask)
    factory = sessionmaker(
        bind=db_session.bind, join_transaction_mode="create_savepoint"
    )
    with pytest.raises(RunConfigurationError, match="yerel çalışma"):
        evaluate_run(factory, model_client, run_id=run_id)

    with factory() as db:
        assert db.get(Run, run_id).settings == recorded_settings
        assert (
            db.scalar(
                select(QuestionExecution.id).where(QuestionExecution.run_id == run_id)
            )
            is None
        )
