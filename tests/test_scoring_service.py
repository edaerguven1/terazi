import pytest
from sqlalchemy import select

from models import Answer, Question, Run, Score
from scoring_service import score_saved_answer


@pytest.mark.parametrize(
    ("response", "expected_score", "expected_valid"),
    [
        ("B", 1, True),
        ("C", 0, True),
        ("A veya B", 0, False),
    ],
)
def test_score_saved_answer(
    session_factory,
    question_ids,
    response,
    expected_score,
    expected_valid,
):
    _, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"

        answer = Answer(
            run_id=run_id,
            question_id=question_id,
            response_text=response,
        )
        db.add(answer)
        db.flush()
        answer_id = answer.id

    with session_factory.begin() as db:
        result = score_saved_answer(db, answer_id)

    assert result == (expected_score, expected_valid)

    with session_factory() as db:
        scores = db.scalars(select(Score).where(Score.answer_id == answer_id)).all()

        metrics = {score.metric_name: score.value for score in scores}

        assert metrics == {
            "accuracy": float(expected_score),
            "format_valid": float(expected_valid),
        }


def test_scoring_same_answer_does_not_duplicate_metrics(
    session_factory,
    question_ids,
):
    _, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"

        answer = Answer(
            run_id=run_id,
            question_id=question_id,
            response_text="B",
        )
        db.add(answer)
        db.flush()
        answer_id = answer.id

    for _ in range(2):
        with session_factory.begin() as db:
            score_saved_answer(db, answer_id)

    with session_factory() as db:
        scores = db.scalars(select(Score).where(Score.answer_id == answer_id)).all()

        assert len(scores) == 2
        assert {score.metric_name: score.value for score in scores} == {
            "accuracy": 1.0,
            "format_valid": 1.0,
        }


@pytest.mark.parametrize(
    ("choice_count", "expected", "response", "score", "valid"),
    [
        (3, "B", "D", 0, False),
        (5, "E", "E", 1, True),
    ],
)
def test_morphology_scoring_uses_available_labels(
    session_factory,
    question_ids,
    choice_count,
    expected,
    response,
    score,
    valid,
):
    _, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        question.task_type = "morphology"
        question.choices = [
            f"Seçenek {number}" for number in range(1, choice_count + 1)
        ]
        question.expected_answer = expected

        answer = Answer(
            run_id=run_id,
            question_id=question_id,
            response_text=response,
        )
        db.add(answer)
        db.flush()
        answer_id = answer.id

    with session_factory.begin() as db:
        assert score_saved_answer(db, answer_id) == (score, valid)

        scores = db.scalars(select(Score).where(Score.answer_id == answer_id)).all()

        assert {item.metric_name: item.value for item in scores} == {
            "accuracy": float(score),
            "format_valid": float(valid),
        }


def test_leading_choice_scoring_separates_accuracy_and_strict_format(
    session_factory,
    question_ids,
):
    _, _, run_id, question_id = question_ids
    with session_factory.begin() as db:
        run = db.get(Run, run_id)
        run.settings = {"parser_rule": "leading-choice-v2"}
        question = db.get(Question, question_id)
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"
        answer = Answer(
            run_id=run_id,
            question_id=question_id,
            response_text="B) Ankara",
        )
        db.add(answer)
        db.flush()
        answer_id = answer.id

    with session_factory.begin() as db:
        assert score_saved_answer(db, answer_id) == (1, True)
        scores = db.scalars(select(Score).where(Score.answer_id == answer_id)).all()
        assert {item.metric_name: item.value for item in scores} == {
            "accuracy": 1.0,
            "format_valid": 0.0,
            "selection_extractable": 1.0,
        }
