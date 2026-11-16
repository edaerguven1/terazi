from datetime import UTC, datetime

import pytest
from sqlalchemy import select

import benchmark_snapshot
from benchmark_snapshot import snapshot_questions
from evaluation_runner import evaluate_run
from models import Answer, Question, QuestionExecution, Run
from run_validation import (
    RunConfigurationError,
    bind_run_snapshot,
    get_default_run_settings,
)


@pytest.fixture
def frozen_run(session_factory, question_ids):
    _, _, run_id, question_id = question_ids
    with session_factory.begin() as db:
        run = db.get(Run, run_id)
        question = db.get(Question, question_id)
        question.passage = "Ankara, Türkiye'nin başkentidir."
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"
        run.settings = get_default_run_settings(db, run)
        bind_run_snapshot(db, run)
        original_settings = dict(run.settings)
    return run_id, question_id, original_settings


@pytest.mark.parametrize(
    "field", ["passage", "question_text", "choices", "expected_answer"]
)
def test_changed_data_is_rejected_before_call(session_factory, frozen_run, field):
    run_id, question_id, original_settings = frozen_run
    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        if field == "choices":
            question.choices = list(reversed(question.choices))
        elif field == "expected_answer":
            question.expected_answer = "C"
        else:
            setattr(question, field, getattr(question, field) + " Değişiklik.")

    class UnexpectedClient:
        assistant_id = 16

        def ask(self, prompt):
            pytest.fail("Veri değişmişse model çağrılmamalı.")

    with pytest.raises(RunConfigurationError, match="özeti değişmiş"):
        evaluate_run(session_factory, UnexpectedClient(), run_id)

    with session_factory() as db:
        run = db.get(Run, run_id)
        assert run.status == "failed"
        assert run.settings == original_settings
        assert db.scalar(select(Answer.id).where(Answer.run_id == run_id)) is None
        assert (
            db.scalar(
                select(QuestionExecution.id).where(QuestionExecution.run_id == run_id)
            )
            is None
        )


def test_changed_prompt_code_is_rejected(session_factory, frozen_run, monkeypatch):
    run_id, _, _ = frozen_run
    original_builder = benchmark_snapshot.build_question_prompt
    monkeypatch.setattr(
        benchmark_snapshot,
        "build_question_prompt",
        lambda question: original_builder(question) + " Değişmiş talimat.",
    )

    class UnexpectedClient:
        assistant_id = 16

        def ask(self, prompt):
            pytest.fail("İstem değişmişse model çağrılmamalı.")

    with pytest.raises(RunConfigurationError, match="prompts_sha256"):
        evaluate_run(session_factory, UnexpectedClient(), run_id)


def test_question_added_after_snapshot_is_rejected(session_factory, frozen_run):
    run_id, question_id, _ = frozen_run
    with session_factory.begin() as db:
        original = db.get(Question, question_id)
        db.add(
            Question(
                benchmark_id=original.benchmark_id,
                question_text="İkinci soru?",
                passage=original.passage,
                choices=list(original.choices),
                expected_answer="B",
            )
        )
    with (
        session_factory.begin() as db,
        pytest.raises(RunConfigurationError, match="özeti değişmiş"),
    ):
        bind_run_snapshot(db, db.get(Run, run_id))


def test_unchanged_snapshot_survives_retry_without_second_call(
    session_factory, frozen_run
):
    run_id, _, original_settings = frozen_run
    calls = []

    class FakeClient:
        assistant_id = 16

        def ask(self, prompt):
            calls.append(prompt)
            with session_factory() as db:
                assert db.get(Run, run_id).settings == original_settings
            return {"message": "B"}

    first_ids = evaluate_run(session_factory, FakeClient(), run_id)
    with session_factory.begin() as db:
        db.get(Run, run_id).status = "failed"
    second_ids = evaluate_run(session_factory, FakeClient(), run_id)

    assert first_ids == second_ids
    assert len(calls) == 1


@pytest.mark.parametrize("has_answer", [False, True])
def test_started_run_without_hashes_cannot_be_backfilled(
    session_factory, frozen_run, has_answer
):
    run_id, question_id, _ = frozen_run
    with session_factory.begin() as db:
        run = db.get(Run, run_id)
        run.settings = get_default_run_settings(db, run)
        run.status = "failed"
        if has_answer:
            db.add(Answer(run_id=run_id, question_id=question_id, response_text="B"))
            db.flush()
        else:
            run.started_at = datetime.now(UTC)
        previous = dict(run.settings)
        with pytest.raises(RunConfigurationError, match="hash bilgileri eksik"):
            bind_run_snapshot(db, run)
        assert run.settings == previous


def test_snapshot_does_not_depend_on_database_ids():
    question = Question(
        id=1,
        benchmark_id=1,
        question_text="Başkent?",
        expected_answer="B",
        passage="Ankara.",
        choices=["İstanbul", "Ankara", "İzmir", "Bursa"],
        task_type="reading",
        source_id="test:1",
    )
    first = snapshot_questions([question])
    question.id = 500
    question.benchmark_id = 20
    assert snapshot_questions([question]) == first
