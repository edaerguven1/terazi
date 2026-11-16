import pytest
from sqlalchemy.orm import sessionmaker

from evaluation_service import (
    ask_and_save_answer,
    claim_question_execution,
)
from models import Answer, Benchmark, Model, Question, QuestionExecution, Run


@pytest.fixture
def evaluation_factory(db_session):
    return sessionmaker(
        bind=db_session.bind,
        join_transaction_mode="create_savepoint",
    )


def test_ask_and_save_answer(db_session, evaluation_factory):
    model = Model(
        name="Test modeli",
        provider="aigency",
        assistant_id=16,
    )
    benchmark = Benchmark(name="Test soru seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    question = Question(
        benchmark_id=benchmark.id,
        question_text="Türkiye'nin başkenti neresidir?",
        expected_answer="Ankara",
    )
    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
    )

    db_session.add_all([question, run])
    db_session.flush()

    class FakeClient:
        assistant_id = 16

        def ask(self, question_text):
            assert question_text == question.question_text
            return {"message": "Ankara"}

    answer_id = ask_and_save_answer(
        session_factory=evaluation_factory,
        client=FakeClient(),
        run_id=run.id,
        question_id=question.id,
    )

    db_session.expire_all()
    saved_answer = db_session.get(Answer, answer_id)

    assert saved_answer is not None
    assert saved_answer.run_id == run.id
    assert saved_answer.question_id == question.id
    assert saved_answer.response_text == "Ankara"


def test_rejects_question_from_another_benchmark(db_session, evaluation_factory):
    model = Model(
        name="Test modeli",
        provider="aigency",
        assistant_id=16,
    )
    run_benchmark = Benchmark(name="Koşunun seti")
    other_benchmark = Benchmark(name="Başka set")

    db_session.add_all([model, run_benchmark, other_benchmark])
    db_session.flush()

    run = Run(
        model_id=model.id,
        benchmark_id=run_benchmark.id,
    )
    question = Question(
        benchmark_id=other_benchmark.id,
        question_text="2 + 2 kaçtır?",
        expected_answer="4",
    )

    db_session.add_all([run, question])
    db_session.flush()

    class UnexpectedClient:
        assistant_id = 16

        def ask(self, question_text):
            pytest.fail("Yanlış sete ait soru modele gönderilmemeli.")

    with pytest.raises(ValueError, match="kıyaslama setine ait değil"):
        ask_and_save_answer(
            session_factory=evaluation_factory,
            client=UnexpectedClient(),
            run_id=run.id,
            question_id=question.id,
        )


def test_rejects_already_answered_question(db_session, evaluation_factory):
    model = Model(
        name="Test modeli",
        provider="aigency",
        assistant_id=16,
    )
    benchmark = Benchmark(name="Test seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    question = Question(
        benchmark_id=benchmark.id,
        question_text="Türkiye'nin başkenti neresidir?",
        expected_answer="Ankara",
    )
    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
    )

    db_session.add_all([question, run])
    db_session.flush()

    existing_answer = Answer(
        run_id=run.id,
        question_id=question.id,
        response_text="Ankara",
    )
    db_session.add(existing_answer)
    db_session.flush()

    class UnexpectedClient:
        assistant_id = 16

        def ask(self, question_text):
            pytest.fail("Cevaplanmış soru tekrar gönderilmemeli.")

    with pytest.raises(ValueError, match="zaten cevaplanmış"):
        ask_and_save_answer(
            session_factory=evaluation_factory,
            client=UnexpectedClient(),
            run_id=run.id,
            question_id=question.id,
        )


def test_rejects_mismatched_assistant(db_session, evaluation_factory):
    model = Model(
        name="Alparslan",
        provider="aigency",
        assistant_id=16,
    )
    benchmark = Benchmark(name="Test seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    question = Question(
        benchmark_id=benchmark.id,
        question_text="Türkiye'nin başkenti neresidir?",
        expected_answer="Ankara",
    )
    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
    )

    db_session.add_all([question, run])
    db_session.flush()

    class UnexpectedClient:
        assistant_id = 277

        def ask(self, question_text):
            pytest.fail("Asistan eşleşmiyorsa istek gönderilmemeli.")

    with pytest.raises(ValueError, match="Koşunun modeli istemciyle eşleşmiyor"):
        ask_and_save_answer(
            session_factory=evaluation_factory,
            client=UnexpectedClient(),
            run_id=run.id,
            question_id=question.id,
        )


def test_question_can_only_be_claimed_once(db_session):
    model = Model(
        name="Test modeli",
        provider="aigency",
        assistant_id=16,
    )
    benchmark = Benchmark(name="Sahiplenme testi seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    question = Question(
        benchmark_id=benchmark.id,
        question_text="Türkiye'nin başkenti neresidir?",
        expected_answer="Ankara",
    )
    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
    )

    db_session.add_all([question, run])
    db_session.flush()

    execution_id = claim_question_execution(
        db_session,
        run.id,
        question.id,
    )

    execution = db_session.get(QuestionExecution, execution_id)
    assert execution is not None
    assert execution.status == "processing"

    with pytest.raises(ValueError, match="işleme kaydı zaten mevcut"):
        claim_question_execution(
            db_session,
            run.id,
            question.id,
        )
