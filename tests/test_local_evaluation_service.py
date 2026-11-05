import pytest
from sqlalchemy import select

from evaluation_service import ask_and_save_answer
from local_model_client import LocalModelClient
from model_client import AigencyClient
from models import Answer, Model, Question, QuestionExecution, Run
from run_validation import RunConfigurationError


def test_local_answer_is_saved(
    session_factory,
    question_ids,
    monkeypatch,
):
    model_id, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        model = db.get(Model, model_id)
        model.provider = "llama_cpp"
        model.assistant_id = None
        model.model_identifier = "erk-14b-q4_k_m"

    client = LocalModelClient(
        base_url="http://127.0.0.1:8081",
        model_identifier="erk-14b-q4_k_m",
    )

    raw_answer = "<think>\n\n</think>\n\nB"

    def fake_ask(question):
        return {"message": raw_answer}

    monkeypatch.setattr(client, "ask", fake_ask)

    answer_id = ask_and_save_answer(
        session_factory=session_factory,
        client=client,
        run_id=run_id,
        question_id=question_id,
    )

    with session_factory() as db:
        answer = db.get(Answer, answer_id)

        assert answer.run_id == run_id
        assert answer.question_id == question_id
        assert answer.response_text == raw_answer

        execution = db.scalar(
            select(QuestionExecution).where(
                QuestionExecution.run_id == run_id,
                QuestionExecution.question_id == question_id,
            )
        )

        assert execution.status == "completed"


def test_wrong_local_model_is_rejected_before_call(
    session_factory,
    question_ids,
    monkeypatch,
):
    model_id, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        model = db.get(Model, model_id)
        model.provider = "llama_cpp"
        model.assistant_id = None
        model.model_identifier = "erk-14b-q4_k_m"

    client = LocalModelClient(
        base_url="http://127.0.0.1:8081",
        model_identifier="baska-model",
    )

    def unexpected_ask(question):
        pytest.fail("Yanlış modele soru gönderilmemeli.")

    monkeypatch.setattr(client, "ask", unexpected_ask)

    with pytest.raises(
        RunConfigurationError,
        match="Koşunun modeli istemciyle eşleşmiyor",
    ):
        ask_and_save_answer(
            session_factory=session_factory,
            client=client,
            run_id=run_id,
            question_id=question_id,
        )

    with session_factory() as db:
        execution = db.scalar(
            select(QuestionExecution).where(
                QuestionExecution.run_id == run_id,
                QuestionExecution.question_id == question_id,
            )
        )

        assert execution is None


@pytest.mark.parametrize(
    ("task_type", "choices"),
    [
        ("reading", ["İstanbul", "Ankara", "İzmir", "Bursa"]),
        ("morphology", ["Kırık'e", "Kırık'a", "Kırıka"]),
        ("morphology", ["Kırık'e", "Kırık'a", "Kırıka", "Kırığ'a", "Kırık'ya"]),
    ],
)
def test_grammar_uses_question_choices_and_saves_answer(
    session_factory,
    question_ids,
    monkeypatch,
    task_type,
    choices,
):
    model_id, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        model = db.get(Model, model_id)
        model.provider = "llama_cpp"
        model.assistant_id = None
        model.model_identifier = "test-model"

        run = db.get(Run, run_id)
        run.settings = {"generation_method": "grammar-choice-v1"}

        question = db.get(Question, question_id)
        question.task_type = task_type
        question.choices = choices
        question.expected_answer = "B"

        if task_type == "reading":
            question.passage = "Ankara, Türkiye'nin başkentidir."
        else:
            question.question_text = "Verilen özel ada yönelme hâli eki getir."
            question.source_id = "test:morphology"
            question.source_data = {
                "kova": "istisna_ozel_ad",
                "gorev": "yonelme",
                "govde": "Kırık",
                "altin": "Kırık'a",
                "secenek": choices,
                "altin_sira": 1,
                "gercek": True,
            }

    client = LocalModelClient(
        base_url="http://127.0.0.1:8081",
        model_identifier="test-model",
    )
    calls = []

    def fake_ask(prompt, *, labels):
        assert labels == "ABCDE"[: len(choices)]
        calls.append(prompt)
        return {"message": "B"}

    monkeypatch.setattr(client, "ask", fake_ask)

    answer_id = ask_and_save_answer(session_factory, client, run_id, question_id)

    assert len(calls) == 1
    with session_factory() as db:
        assert db.get(Answer, answer_id).response_text == "B"
        execution = db.scalar(
            select(QuestionExecution).where(
                QuestionExecution.run_id == run_id,
                QuestionExecution.question_id == question_id,
            )
        )
        assert execution.status == "completed"


@pytest.mark.parametrize(
    ("provider", "method", "choices", "error"),
    [
        ("aigency", "grammar-choice-v1", ["A", "B", "C", "D"], "sağlayıcı"),
        ("llama_cpp", "unknown-method", ["A", "B", "C", "D"], "yöntemi"),
        ("llama_cpp", "grammar-choice-v1", ["A", "B"], "üç ile beş"),
        ("llama_cpp", "grammar-choice-v1", list("ABCDEF"), "üç ile beş"),
    ],
)
def test_invalid_generation_is_rejected_before_claim_and_call(
    session_factory,
    question_ids,
    monkeypatch,
    provider,
    method,
    choices,
    error,
):
    model_id, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        model = db.get(Model, model_id)
        model.provider = provider
        model.assistant_id = 16 if provider == "aigency" else None
        model.model_identifier = "test-model" if provider == "llama_cpp" else None
        run = db.get(Run, run_id)
        run.settings = {"generation_method": method}
        question = db.get(Question, question_id)
        question.choices = choices

    client = (
        AigencyClient("https://example.invalid", "test-token", 16)
        if provider == "aigency"
        else LocalModelClient("http://127.0.0.1:8081", "test-model")
    )

    def unexpected_ask(*args, **kwargs):
        pytest.fail("Geçersiz üretim yöntemiyle modele çağrı yapılmamalı.")

    monkeypatch.setattr(client, "ask", unexpected_ask)

    with pytest.raises(ValueError, match=error):
        ask_and_save_answer(session_factory, client, run_id, question_id)

    with session_factory() as db:
        assert db.scalar(select(Answer.id).where(Answer.run_id == run_id)) is None
        assert (
            db.scalar(
                select(QuestionExecution.id).where(QuestionExecution.run_id == run_id)
            )
            is None
        )
