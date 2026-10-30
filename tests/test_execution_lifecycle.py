from evaluation_service import (
    prepare_question_execution,
    save_execution_answer,
)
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
