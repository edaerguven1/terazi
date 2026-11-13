import pytest
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

import evaluation_runner
from benchmark_snapshot import snapshot_questions
from evaluation_runner import evaluate_question, evaluate_run
from model_client import ModelClientError
from models import Answer, Question, QuestionExecution, Run, Score
from run_validation import DEFAULT_RUN_SETTINGS, MORPHOLOGY_RUN_SETTINGS
from scoring_service import score_saved_answer


def test_evaluate_question_saves_answer_and_scores(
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

    calls = []

    class FakeClient:
        assistant_id = 16

        def ask(self, prompt):
            calls.append(prompt)
            assert "Ankara, Türkiye'nin başkentidir." in prompt
            assert "B) Ankara" in prompt
            return {"message": "B"}

    answer_id = evaluate_question(
        session_factory=session_factory,
        client=FakeClient(),
        run_id=run_id,
        question_id=question_id,
    )

    with session_factory() as db:
        answer = db.get(Answer, answer_id)
        assert answer is not None
        assert answer.response_text == "B"

        scores = db.scalars(select(Score).where(Score.answer_id == answer_id)).all()

        assert {score.metric_name: score.value for score in scores} == {
            "accuracy": 1.0,
            "format_valid": 1.0,
        }

        execution = db.scalar(
            select(QuestionExecution).where(
                QuestionExecution.run_id == run_id,
                QuestionExecution.question_id == question_id,
            )
        )

        assert execution is not None
        assert execution.status == "completed"

    assert len(calls) == 1


def test_scoring_failure_preserves_answer(
    session_factory,
    question_ids,
    monkeypatch,
):
    _, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        question.passage = "Ankara, Türkiye'nin başkentidir."
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"

    calls = []

    class FakeClient:
        assistant_id = 16

        def ask(self, prompt):
            calls.append(prompt)
            return {"message": "B"}

    def broken_scoring(db, answer_id):
        raise SQLAlchemyError("Puanlama kaydı başarısız.")

    monkeypatch.setattr(
        evaluation_runner,
        "score_saved_answer",
        broken_scoring,
    )

    with pytest.raises(SQLAlchemyError):
        evaluate_question(
            session_factory,
            FakeClient(),
            run_id,
            question_id,
        )

    with session_factory() as db:
        answer = db.scalar(
            select(Answer).where(
                Answer.run_id == run_id,
                Answer.question_id == question_id,
            )
        )

        assert answer is not None
        assert answer.response_text == "B"
        answer_id = answer.id

        assert db.scalar(select(Score).where(Score.answer_id == answer_id)) is None

    with session_factory.begin() as db:
        result = score_saved_answer(db, answer_id)

    assert result == (1, True)
    assert len(calls) == 1


def test_evaluate_run_completes_all_questions(
    session_factory,
    question_ids,
):
    _, benchmark_id, run_id, question_id = question_ids

    with session_factory.begin() as db:
        first = db.get(Question, question_id)
        first.passage = "Ankara, Türkiye'nin başkentidir."
        first.question_text = "Türkiye'nin başkenti neresidir?"
        first.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        first.expected_answer = "B"

        second = Question(
            benchmark_id=benchmark_id,
            passage="Paris, Fransa'nın başkentidir.",
            question_text="Fransa'nın başkenti neresidir?",
            choices=["Lyon", "Paris", "Nice", "Marsilya"],
            expected_answer="B",
        )
        db.add(second)
        db.flush()

        expected_question_ids = [first.id, second.id]

    calls = []

    class FakeClient:
        assistant_id = 16

        def ask(self, prompt):
            calls.append(prompt)
            return {"message": "B"}

    answer_ids = evaluate_run(
        session_factory=session_factory,
        client=FakeClient(),
        run_id=run_id,
    )

    assert len(calls) == 2
    assert len(answer_ids) == 2

    with session_factory() as db:
        run = db.get(Run, run_id)
        assert run.status == "completed"

        answers = [db.get(Answer, answer_id) for answer_id in answer_ids]

        assert [answer.question_id for answer in answers] == expected_question_ids
        assert all(answer.run_id == run_id for answer in answers)

        for answer_id in answer_ids:
            scores = db.scalars(select(Score).where(Score.answer_id == answer_id)).all()

            assert {score.metric_name: score.value for score in scores} == {
                "accuracy": 1.0,
                "format_valid": 1.0,
                "selection_extractable": 1.0,
            }


def test_failed_run_reuses_saved_answer(
    session_factory,
    question_ids,
    monkeypatch,
):
    _, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        question.passage = "Ankara, Türkiye'nin başkentidir."
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"

    calls = []

    class FakeClient:
        assistant_id = 16

        def ask(self, prompt):
            calls.append(prompt)
            return {"message": "B"}

    def broken_scoring(db, answer_id):
        raise SQLAlchemyError("Puanlama başarısız.")

    with monkeypatch.context() as patch:
        patch.setattr(
            evaluation_runner,
            "score_saved_answer",
            broken_scoring,
        )

        with pytest.raises(SQLAlchemyError):
            evaluate_run(session_factory, FakeClient(), run_id)

    with session_factory() as db:
        assert db.get(Run, run_id).status == "failed"

        saved_answer_id = db.scalar(
            select(Answer.id).where(
                Answer.run_id == run_id,
                Answer.question_id == question_id,
            )
        )
        assert saved_answer_id is not None

    answer_ids = evaluate_run(session_factory, FakeClient(), run_id)

    assert answer_ids == [saved_answer_id]
    assert len(calls) == 1

    with session_factory() as db:
        assert db.get(Run, run_id).status == "completed"

        scores = db.scalars(
            select(Score).where(Score.answer_id == saved_answer_id)
        ).all()

        assert {score.metric_name: score.value for score in scores} == {
            "accuracy": 1.0,
            "format_valid": 1.0,
            "selection_extractable": 1.0,
        }


def test_failed_model_call_is_not_repeated(
    session_factory,
    question_ids,
):
    _, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        question.passage = "Ankara, Türkiye'nin başkentidir."
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"

    calls = []

    class FailingClient:
        assistant_id = 16

        def ask(self, prompt):
            calls.append(prompt)
            raise ModelClientError("Model yanıtı alınamadı.")

    with pytest.raises(ModelClientError):
        evaluate_run(session_factory, FailingClient(), run_id)

    with session_factory() as db:
        assert db.get(Run, run_id).status == "failed"

        execution = db.scalar(
            select(QuestionExecution).where(
                QuestionExecution.run_id == run_id,
                QuestionExecution.question_id == question_id,
            )
        )
        assert execution.status == "uncertain"

        assert db.scalar(select(Answer).where(Answer.run_id == run_id)) is None

    with pytest.raises(ValueError, match="işleme kaydı zaten mevcut"):
        evaluate_run(session_factory, FailingClient(), run_id)

    assert len(calls) == 1


def test_evaluate_run_selects_queued_work(
    session_factory,
    question_ids,
):
    _, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        run = db.get(Run, run_id)
        run.status = "queued"

        question = db.get(Question, question_id)
        question.passage = "Ankara, Türkiye'nin başkentidir."
        question.question_text = "Türkiye'nin başkenti neresidir?"
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"

    calls = []

    class FakeClient:
        assistant_id = 16

        def ask(self, prompt):
            calls.append(prompt)
            return {"message": "B"}

    answer_ids = evaluate_run(
        session_factory=session_factory,
        client=FakeClient(),
    )

    assert len(calls) == 1
    assert len(answer_ids) == 1

    with session_factory() as db:
        assert db.get(Run, run_id).status == "completed"

        answer = db.get(Answer, answer_ids[0])

        assert answer.run_id == run_id
        assert answer.question_id == question_id
        assert answer.response_text == "B"


def test_queue_does_not_start_pending_run(
    session_factory,
    question_ids,
):
    _, _, run_id, _ = question_ids

    class UnexpectedClient:
        assistant_id = 16

        def ask(self, prompt):
            pytest.fail("Kuyruğa alınmamış koşu modeli çağırmamalı.")

    answer_ids = evaluate_run(
        session_factory=session_factory,
        client=UnexpectedClient(),
    )

    assert answer_ids == []

    with session_factory() as db:
        assert db.get(Run, run_id).status == "pending"


def test_interrupt_marks_run_and_question(
    session_factory,
    question_ids,
):
    _, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        question.passage = "Ankara, Türkiye'nin başkentidir."
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"

    class InterruptedClient:
        assistant_id = 16

        def ask(self, prompt):
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        evaluate_run(
            session_factory,
            InterruptedClient(),
            run_id,
        )

    with session_factory() as db:
        assert db.get(Run, run_id).status == "failed"

        execution = db.scalar(
            select(QuestionExecution).where(
                QuestionExecution.run_id == run_id,
                QuestionExecution.question_id == question_id,
            )
        )

        assert execution.status == "uncertain"


def test_invalid_queued_run_is_marked_failed(
    session_factory,
    question_ids,
):
    _, _, run_id, _ = question_ids

    with session_factory.begin() as db:
        run = db.get(Run, run_id)
        run.status = "queued"

    class UnexpectedClient:
        assistant_id = 16

        def ask(self, prompt):
            pytest.fail("Geçersiz soru modele gönderilmemeli.")

    with pytest.raises(ValueError, match="metni veya seçenekleri eksik"):
        evaluate_run(
            session_factory=session_factory,
            client=UnexpectedClient(),
        )

    with session_factory() as db:
        saved = db.get(Run, run_id)

        assert saved.status == "failed"
        assert saved.error_message == ("Koşudaki sorunun metni veya seçenekleri eksik.")

    answer_ids = evaluate_run(
        session_factory=session_factory,
        client=UnexpectedClient(),
    )

    assert answer_ids == []


@pytest.mark.parametrize("expected_answer", ["F", "b", "AB", ""])
def test_invalid_expected_answer_marks_run_failed(
    session_factory,
    question_ids,
    expected_answer,
):
    _, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        db.get(Run, run_id).status = "queued"

        question = db.get(Question, question_id)
        question.passage = "Deneme metni."
        question.choices = ["Bir", "İki", "Üç", "Dört"]
        question.expected_answer = expected_answer

    class UnexpectedClient:
        assistant_id = 16

        def ask(self, prompt):
            pytest.fail("Geçersiz soru modele gönderilmemeli.")

    with pytest.raises(ValueError, match="doğru seçeneği geçersiz"):
        evaluate_run(session_factory, UnexpectedClient())

    with session_factory() as db:
        run = db.get(Run, run_id)

        assert run.status == "failed"
        assert run.error_message == ("Koşudaki sorunun doğru seçeneği geçersiz.")


def test_run_records_method_and_times(session_factory, question_ids):
    _, _, run_id, question_id = question_ids

    expected_settings = dict(DEFAULT_RUN_SETTINGS)

    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        question.passage = "Ankara, Türkiye'nin başkentidir."
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"
        expected_settings.update(snapshot_questions([question]))

    class FakeClient:
        assistant_id = 16

        def ask(self, prompt):
            with session_factory() as db:
                run = db.get(Run, run_id)

                assert run.settings == expected_settings
                assert run.status == "running"
                assert run.started_at is not None
                assert run.finished_at is None

            return {"message": "B"}

    evaluate_run(session_factory, FakeClient(), run_id)

    with session_factory() as db:
        run = db.get(Run, run_id)

        assert run.settings == expected_settings
        assert run.status == "completed"
        assert run.started_at is not None
        assert run.finished_at is not None
        assert run.finished_at >= run.started_at


@pytest.mark.parametrize("name", ["prompt_version", "parser_rule"])
def test_run_rejects_unsupported_method(
    session_factory,
    question_ids,
    name,
):
    _, _, run_id, _ = question_ids

    with session_factory.begin() as db:
        run = db.get(Run, run_id)
        run.settings = {
            **DEFAULT_RUN_SETTINGS,
            name: "unsupported",
        }

    class UnexpectedClient:
        assistant_id = 16

        def ask(self, prompt):
            pytest.fail("Desteklenmeyen yöntemle çağrı yapılmamalı.")

    with pytest.raises(ValueError, match="Desteklenmeyen yöntem"):
        evaluate_run(session_factory, UnexpectedClient(), run_id)

    with session_factory() as db:
        run = db.get(Run, run_id)

        assert run.status == "failed"
        assert run.settings[name] == "unsupported"


def test_evaluate_morphology_run(session_factory, question_ids):
    _, _, run_id, question_id = question_ids

    record = {
        "kimlik": "test-proper-noun",
        "kova": "istisna_ozel_ad",
        "gorev": "yonelme",
        "govde": "Kırık",
        "altin": "Kırık'a",
        "secenek": ["Kırık'e", "Kırık'a", "Kırıka"],
        "altin_sira": 1,
        "gercek": True,
    }

    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        question.task_type = "morphology"
        question.question_text = "Verilen özel ada yönelme hâli eki getir."
        question.expected_answer = "B"
        question.choices = list(record["secenek"])
        question.passage = None
        question.source_id = "turkmorfbench:3.8.0:cekirdek:test-proper-noun"
        question.source_data = record
        expected_settings = MORPHOLOGY_RUN_SETTINGS | snapshot_questions([question])

    class FakeClient:
        assistant_id = 16

        def ask(self, prompt):
            assert "Gövde: Kırık" in prompt
            assert "A, B, C." in prompt
            return {"message": "B"}

    answer_ids = evaluate_run(
        session_factory,
        FakeClient(),
        run_id,
    )

    assert len(answer_ids) == 1

    with session_factory() as db:
        run = db.get(Run, run_id)
        answer = db.get(Answer, answer_ids[0])

        assert run.status == "completed"
        assert run.settings == expected_settings
        assert answer.response_text == "B"

        scores = db.scalars(select(Score).where(Score.answer_id == answer.id)).all()

        assert {item.metric_name: item.value for item in scores} == {
            "accuracy": 1.0,
            "format_valid": 1.0,
            "selection_extractable": 1.0,
        }
