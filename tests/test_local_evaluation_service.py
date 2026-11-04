import pytest
from sqlalchemy import select

from evaluation_service import ask_and_save_answer
from local_model_client import LocalModelClient
from models import Answer, Model, QuestionExecution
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
