import pytest
from sqlalchemy import select

from models import Answer, Question, Score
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
