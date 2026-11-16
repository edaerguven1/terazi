import httpx
import pytest
from sqlalchemy import select
from turkmorfbench import veri

from evaluation_runner import evaluate_run
from evren_client import EvrenClient
from local_model_client import LocalModelClient
from model_client import ModelClientError
from models import Answer, Model, Question, QuestionExecution, Run
from morphology_data import convert_turkmorfbench_record, get_morphology_instruction
from run_validation import get_default_run_settings


@pytest.mark.parametrize("provider", ["aigency", "llama_cpp", "evren"])
@pytest.mark.parametrize("task_type", ["reading", "morphology"])
def test_output_budget_depends_on_task_and_supported_provider(
    session_factory, question_ids, provider, task_type
):
    model_id, _, run_id, question_id = question_ids
    with session_factory.begin() as db:
        model = db.get(Model, model_id)
        model.provider = provider
        model.assistant_id = 16 if provider == "aigency" else None
        model.model_identifier = None if provider == "aigency" else "test-model"
        db.get(Question, question_id).task_type = task_type
        db.flush()
        settings = get_default_run_settings(db, db.get(Run, run_id))
        if provider == "aigency":
            assert "max_tokens" not in settings
        else:
            assert settings["max_tokens"] == (256 if task_type == "morphology" else 128)


@pytest.mark.parametrize("provider", ["llama_cpp", "evren"])
def test_morphology_run_sends_and_records_256_tokens(
    session_factory, question_ids, monkeypatch, provider
):
    model_id, _, run_id, question_id = question_ids
    record = next(
        row for row in veri.yukle(katman="cekirdek") if row["kova"] == "istisna_ozel_ad"
    )
    source_id = f"turkmorfbench:3.8.0:cekirdek:{record['kimlik']}"
    item = convert_turkmorfbench_record(record, source_id)
    expected = "ABCDE"[item.correct_index]
    with session_factory.begin() as db:
        model = db.get(Model, model_id)
        model.provider = provider
        model.assistant_id = None
        model.model_identifier = "test-model"
        question = db.get(Question, question_id)
        question.task_type = "morphology"
        question.source_id = source_id
        question.source_data = record
        question.question_text = get_morphology_instruction(item)
        question.choices = list(item.choices)
        question.expected_answer = expected
    if provider == "llama_cpp":
        client = LocalModelClient(
            "http://example.test",
            "test-model",
            runtime_settings={
                "provider": "llama_cpp",
                "model_identifier": "test-model",
                "runtime_version": "test",
                "context_size": 2048,
            },
        )
    else:
        client = EvrenClient("http://example.test/v1", "test-secret", "test-model")
    calls = []

    def fake_post(url, **kwargs):
        calls.append(kwargs["json"])
        assert kwargs["json"]["max_tokens"] == 256
        return httpx.Response(
            200,
            json={
                "model": "test-model",
                "choices": [
                    {"message": {"content": expected}, "finish_reason": "stop"}
                ],
            },
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    answer_ids = evaluate_run(session_factory, client, run_id)
    assert len(answer_ids) == len(calls) == 1
    with session_factory() as db:
        run = db.get(Run, run_id)
        assert run.status == "completed" and run.settings["max_tokens"] == 256
        assert db.get(Answer, answer_ids[0]).response_text == expected
        assert (
            db.scalar(
                select(QuestionExecution.status).where(
                    QuestionExecution.run_id == run_id
                )
            )
            == "completed"
        )


@pytest.mark.parametrize("client_kind", ["local", "evren"])
@pytest.mark.parametrize("budget", [0, -1, True, "256"])
def test_invalid_output_budget_never_reaches_http(monkeypatch, client_kind, budget):
    client = (
        LocalModelClient("http://example.test", "test-model")
        if client_kind == "local"
        else EvrenClient("http://example.test", "test-secret", "test-model")
    )

    def unexpected_post(*args, **kwargs):
        pytest.fail("Geçersiz token sınırı modele gönderilmemeli.")

    monkeypatch.setattr(httpx, "post", unexpected_post)
    with pytest.raises(ModelClientError, match="pozitif bir tamsayı"):
        client.ask("Soru", max_tokens=budget)
