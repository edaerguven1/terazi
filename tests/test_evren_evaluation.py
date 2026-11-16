import pytest
from sqlalchemy import select

import evaluation_service
import worker
from evaluation_runner import evaluate_run, select_queued_run
from evaluation_service import ask_and_save_answer
from evren_client import EvrenClient
from local_model_client import LocalModelClient
from model_client import ModelClientError
from models import Answer, Benchmark, Model, Question, QuestionExecution, Run, Score
from run_validation import (
    RunConfigurationError,
    get_default_run_settings,
    validate_model_connection,
)


@pytest.fixture
def evren_client():
    return EvrenClient("https://example.test/v1", "test-secret", "gemma-4-31b")


@pytest.fixture
def evren_run(session_factory, question_ids):
    model_id, _, run_id, question_id = question_ids
    with session_factory.begin() as db:
        model = db.get(Model, model_id)
        model.provider = "evren"
        model.assistant_id = None
        model.model_identifier = "gemma-4-31b"
        question = db.get(Question, question_id)
        question.passage = "Ankara, Türkiye'nin başkentidir."
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"
    return run_id, question_id


def test_evren_run_saves_answer_scores_and_settings(
    session_factory, evren_run, evren_client, monkeypatch
):
    run_id, question_id = evren_run
    calls = []

    def fake_ask(prompt):
        assert "Ankara, Türkiye'nin başkentidir." in prompt
        calls.append(prompt)
        return {"message": "B"}

    monkeypatch.setattr(evren_client, "ask", fake_ask)
    answer_ids = evaluate_run(session_factory, evren_client, run_id)

    assert len(calls) == len(answer_ids) == 1
    with session_factory() as db:
        run = db.get(Run, run_id)
        assert run.status == "completed"
        assert run.started_at is not None
        assert run.finished_at is not None
        assert run.settings["provider"] == "evren"
        assert run.settings["model_identifier"] == "gemma-4-31b"
        assert run.settings["temperature"] == 0
        assert run.settings["thinking"] is False
        assert run.settings["max_tokens"] == 128
        assert "test-secret" not in str(run.settings)
        answer = db.get(Answer, answer_ids[0])
        assert answer.response_text == "B"
        assert answer.question_id == question_id
        scores = db.scalars(select(Score).where(Score.answer_id == answer.id)).all()
        assert {score.metric_name: score.value for score in scores} == {
            "accuracy": 1.0,
            "format_valid": 1.0,
            "selection_extractable": 1.0,
        }
        execution = db.scalar(
            select(QuestionExecution).where(QuestionExecution.run_id == run_id)
        )
        assert execution.status == "completed"


@pytest.mark.parametrize(
    ("provider", "identifier", "target_index"),
    [("evren", "gemma-4-31b", 2), ("llama_cpp", "gemma-4-31b", 1)],
)
def test_queue_isolates_provider_and_model(
    session_factory, provider, identifier, target_index
):
    with session_factory.begin() as db:
        benchmark = Benchmark(name="EVREN kuyruk testi")
        models = [
            Model(name="AIGENCY", provider="aigency", assistant_id=16),
            Model(name="Yerel", provider="llama_cpp", model_identifier="gemma-4-31b"),
            Model(name="EVREN", provider="evren", model_identifier="gemma-4-31b"),
            Model(name="Diğer EVREN", provider="evren", model_identifier="other-model"),
        ]
        db.add_all([benchmark, *models])
        db.flush()
        runs = [
            Run(model_id=model.id, benchmark_id=benchmark.id, status="queued")
            for model in models
        ]
        db.add_all(runs)
        db.flush()

        selected = select_queued_run(db, model_identifier=identifier, provider=provider)

        assert selected.id == runs[target_index].id
        assert all(run.status == "queued" for run in runs)


@pytest.mark.parametrize("client_kind", ["local", "other-evren"])
def test_wrong_client_rejected_before_claim(
    session_factory, evren_run, monkeypatch, client_kind
):
    run_id, question_id = evren_run
    client = (
        LocalModelClient("http://example.test", "gemma-4-31b")
        if client_kind == "local"
        else EvrenClient("https://example.test/v1", "test-secret", "other-model")
    )

    def unexpected_ask(*args, **kwargs):
        pytest.fail("Yanlış istemci modele istek göndermemeli.")

    monkeypatch.setattr(client, "ask", unexpected_ask)
    with pytest.raises(RunConfigurationError, match="istemciyle eşleşmiyor"):
        ask_and_save_answer(session_factory, client, run_id, question_id)

    with session_factory() as db:
        assert (
            db.scalar(
                select(QuestionExecution.id).where(QuestionExecution.run_id == run_id)
            )
            is None
        )


@pytest.mark.parametrize("identifier", [None, "", "  ", "auto", " AUTO "])
def test_evren_connection_requires_fixed_identifier(identifier):
    model = Model(name="EVREN", provider="evren", model_identifier=identifier)
    with pytest.raises(RunConfigurationError):
        validate_model_connection(model)


def test_evren_run_marks_failed_and_uncertain_on_call_error(
    session_factory, evren_run, evren_client, monkeypatch
):
    run_id, _ = evren_run
    calls = []

    def failed_ask(prompt):
        calls.append(prompt)
        raise ModelClientError("Zaman aşımı.")

    monkeypatch.setattr(evren_client, "ask", failed_ask)
    with pytest.raises(ModelClientError, match="Zaman aşımı"):
        evaluate_run(session_factory, evren_client, run_id)

    assert len(calls) == 1
    with session_factory() as db:
        run = db.get(Run, run_id)
        assert run.status == "failed"
        assert run.error_message == "Zaman aşımı."
        assert db.scalar(select(Answer.id).where(Answer.run_id == run_id)) is None
        execution = db.scalar(
            select(QuestionExecution).where(QuestionExecution.run_id == run_id)
        )
        assert execution.status == "uncertain"


def test_evren_retry_rejects_changed_settings(
    session_factory, evren_run, evren_client, monkeypatch
):
    run_id, _ = evren_run
    with session_factory.begin() as db:
        run = db.get(Run, run_id)
        run.status = "failed"
        run.settings = get_default_run_settings(db, run) | {"thinking": True}

    def unexpected_ask(*args, **kwargs):
        pytest.fail("Değişmiş ayarlarla soru gönderilmemeli.")

    monkeypatch.setattr(evren_client, "ask", unexpected_ask)
    with pytest.raises(RunConfigurationError, match="thinking"):
        evaluate_run(session_factory, evren_client, run_id)


def test_evren_worker_does_not_require_other_provider_credentials(monkeypatch):
    monkeypatch.setenv("EVREN_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("EVREN_API_KEY", "test-secret")
    monkeypatch.setenv("EVREN_MODEL_IDENTIFIER", "gemma-4-31b")
    monkeypatch.delenv("AIGENCY_API_TOKEN", raising=False)
    monkeypatch.delenv("LOCAL_MODEL_IDENTIFIER", raising=False)
    calls = []

    def fake_evaluate_run(session_factory, client):
        assert isinstance(client, EvrenClient)
        assert client.model_identifier == "gemma-4-31b"
        assert client.base_url == "https://example.test/v1"
        calls.append(client)
        return []

    monkeypatch.setattr(worker, "evaluate_run", fake_evaluate_run)
    worker.main(provider="evren")
    assert len(calls) == 1


def test_answer_saves_usage_and_request_latency(
    session_factory, evren_run, evren_client, monkeypatch
):
    run_id, question_id = evren_run
    usage = {"prompt_tokens": 31, "completion_tokens": 3, "total_tokens": 34}
    clock = iter([100.0, 102.5])
    monkeypatch.setattr(evaluation_service.time, "perf_counter", lambda: next(clock))
    monkeypatch.setattr(
        evren_client,
        "ask",
        lambda prompt: {
            "message": "B",
            "usage": usage,
            "finish_reason": "length",
        },
    )

    answer_id = ask_and_save_answer(session_factory, evren_client, run_id, question_id)

    with session_factory() as db:
        answer = db.get(Answer, answer_id)
        assert answer.latency_seconds == 2.5
        assert answer.usage == usage
        assert answer.finish_reason == "length"
