from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from sqlalchemy import delete, event, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

import evaluation_service
from evaluation_service import (
    ask_and_save_answer,
    prepare_question_execution,
    save_execution_answer,
)
from model_client import ModelClientError
from models import Answer, Benchmark, Model, Question, QuestionExecution, Run


def test_prepare_question_saves_claim(session_factory):
    with session_factory.begin() as db:
        model = Model(
            name="Test modeli",
            provider="aigency",
            assistant_id=16,
        )
        benchmark = Benchmark(name="Hazırlık testi seti")

        db.add_all([model, benchmark])
        db.flush()

        question = Question(
            benchmark_id=benchmark.id,
            question_text="Türkiye'nin başkenti neresidir?",
            expected_answer="Ankara",
        )
        run = Run(
            model_id=model.id,
            benchmark_id=benchmark.id,
        )

        db.add_all([question, run])
        db.flush()

        run_id = run.id
        question_id = question.id

    prepared = prepare_question_execution(
        session_factory=session_factory,
        run_id=run_id,
        question_id=question_id,
        assistant_id=16,
    )

    assert prepared.question_text == "Türkiye'nin başkenti neresidir?"
    assert prepared.run_id == run_id
    assert prepared.question_id == question_id

    with session_factory() as db:
        execution = db.get(QuestionExecution, prepared.execution_id)

        assert execution is not None
        assert execution.status == "processing"
        assert execution.run_id == run_id
        assert execution.question_id == question_id
    answer_id = save_execution_answer(
        session_factory=session_factory,
        prepared=prepared,
        response_text="Ankara",
    )

    with session_factory() as db:
        answer = db.get(Answer, answer_id)
        execution = db.get(QuestionExecution, prepared.execution_id)

        assert answer is not None
        assert answer.response_text == "Ankara"
        assert answer.run_id == run_id
        assert answer.question_id == question_id

        assert execution is not None
        assert execution.status == "completed"
        assert execution.finished_at is not None


@pytest.fixture
def question_ids(session_factory):
    return seed_question(session_factory)


def seed_question(factory):
    with factory.begin() as db:
        model = Model(name="Akış modeli", provider="aigency", assistant_id=16)
        benchmark = Benchmark(name="Akış seti")
        db.add_all([model, benchmark])
        db.flush()
        question = Question(
            benchmark_id=benchmark.id,
            question_text="Başkent?",
            expected_answer="Ankara",
        )
        run = Run(model_id=model.id, benchmark_id=benchmark.id)
        db.add_all([question, run])
        db.flush()
        return model.id, benchmark.id, run.id, question.id


@pytest.mark.parametrize("failure", ["timeout", "save", "empty"])
def test_failed_execution_is_not_sent_again(
    session_factory, question_ids, monkeypatch, failure
):
    _, _, run_id, question_id = question_ids
    calls = []

    class Client:
        assistant_id = 16

        def ask(self, text):
            calls.append(text)
            if failure == "timeout":
                raise ModelClientError("Zaman aşımı")
            return {"message": "" if failure == "empty" else "Ankara"}

    if failure == "save":

        def broken_save(*args):
            raise SQLAlchemyError("Kayıt başarısız")

        monkeypatch.setattr(evaluation_service, "save_execution_answer", broken_save)

    with pytest.raises((ModelClientError, SQLAlchemyError, ValueError)):
        ask_and_save_answer(session_factory, Client(), run_id, question_id)

    with session_factory() as db:
        execution = db.scalar(
            select(QuestionExecution).where(
                QuestionExecution.run_id == run_id,
                QuestionExecution.question_id == question_id,
            )
        )
        assert execution.status == "uncertain"
        assert execution.finished_at is not None
        assert db.scalar(select(Answer).where(Answer.run_id == run_id)) is None

    with pytest.raises(ValueError, match="işleme kaydı zaten mevcut"):
        ask_and_save_answer(session_factory, Client(), run_id, question_id)
    assert len(calls) == 1


def test_success_closes_sessions_and_blocks_concurrent_call(db_engine):
    # Gerçek commit ve iki ayrı bağlantı: savepoint fixture eşzamanlılığı kanıtlamaz.
    factory = sessionmaker(bind=db_engine)
    model_id, benchmark_id, run_id, question_id = seed_question(factory)
    entered = Event()
    release = Event()
    calls = []

    class Client:
        assistant_id = 16

        def ask(self, text):
            calls.append(text)
            assert db_engine.pool.checkedout() == 0
            entered.set()
            assert release.wait(timeout=10)
            return {"message": "Ankara"}

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(
                ask_and_save_answer, factory, Client(), run_id, question_id
            )
            try:
                assert entered.wait(timeout=10)
                second = executor.submit(
                    ask_and_save_answer, factory, Client(), run_id, question_id
                )
                with pytest.raises(ValueError, match="işleme kaydı zaten mevcut"):
                    second.result(timeout=5)
            finally:
                release.set()
            answer_id = first.result(timeout=10)

        with factory() as db:
            answer = db.get(Answer, answer_id)
            execution = db.scalar(
                select(QuestionExecution).where(QuestionExecution.run_id == run_id)
            )
            assert answer.response_text == "Ankara"
            assert execution.status == "completed"
            assert execution.finished_at is not None
        with pytest.raises(ValueError, match="zaten cevaplanmış"):
            ask_and_save_answer(factory, Client(), run_id, question_id)
        assert len(calls) == 1
    finally:
        with factory.begin() as db:
            db.execute(delete(Answer).where(Answer.run_id == run_id))
            db.execute(
                delete(QuestionExecution).where(QuestionExecution.run_id == run_id)
            )
            db.execute(delete(Run).where(Run.id == run_id))
            db.execute(delete(Question).where(Question.id == question_id))
            db.execute(delete(Model).where(Model.id == model_id))
            db.execute(delete(Benchmark).where(Benchmark.id == benchmark_id))


def test_answer_commit_failure_rolls_back_then_marks_uncertain(
    session_factory, question_ids
):
    _, _, run_id, question_id = question_ids

    class Client:
        assistant_id = 16

        def ask(self, text):
            return {"message": "Ankara"}

    def reject_answer_commit(db):
        if any(isinstance(record, Answer) for record in db.identity_map.values()):
            raise SQLAlchemyError("Cevap transaction hatası")

    event.listen(session_factory, "before_commit", reject_answer_commit)
    try:
        with pytest.raises(SQLAlchemyError, match="transaction hatası"):
            ask_and_save_answer(session_factory, Client(), run_id, question_id)
    finally:
        event.remove(session_factory, "before_commit", reject_answer_commit)

    with session_factory() as db:
        assert db.scalar(select(Answer).where(Answer.run_id == run_id)) is None
        execution = db.scalar(
            select(QuestionExecution).where(QuestionExecution.run_id == run_id)
        )
        assert execution.status == "uncertain"


def test_failed_status_write_keeps_claim_and_original_error(
    session_factory, question_ids, monkeypatch
):
    _, _, run_id, question_id = question_ids

    class Client:
        assistant_id = 16

        def ask(self, text):
            raise ModelClientError("Asıl çağrı hatası")

    def unavailable(*args):
        raise SQLAlchemyError("DB erişilemiyor")

    monkeypatch.setattr(evaluation_service, "mark_execution_uncertain", unavailable)
    with pytest.raises(ModelClientError, match="Asıl çağrı hatası"):
        ask_and_save_answer(session_factory, Client(), run_id, question_id)

    with session_factory() as db:
        execution = db.scalar(
            select(QuestionExecution).where(QuestionExecution.run_id == run_id)
        )
        assert execution.status == "processing"
    with pytest.raises(ValueError, match="işleme kaydı zaten mevcut"):
        ask_and_save_answer(session_factory, Client(), run_id, question_id)


def test_reading_question_sends_passage_and_choices(
    session_factory,
    question_ids,
):
    _, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        question.passage = "Ankara, Türkiye'nin başkentidir."
        question.question_text = "Türkiye'nin başkenti neresidir?"
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"

    class FakeClient:
        assistant_id = 16

        def ask(self, prompt):
            assert "Ankara, Türkiye'nin başkentidir." in prompt
            assert "Türkiye'nin başkenti neresidir?" in prompt
            assert "A) İstanbul" in prompt
            assert "B) Ankara" in prompt
            assert "C) İzmir" in prompt
            assert "D) Bursa" in prompt
            assert prompt.endswith("Cevap:")

            return {"message": "B"}

    answer_id = ask_and_save_answer(
        session_factory=session_factory,
        client=FakeClient(),
        run_id=run_id,
        question_id=question_id,
    )

    with session_factory() as db:
        answer = db.get(Answer, answer_id)

        assert answer is not None
        assert answer.response_text == "B"
