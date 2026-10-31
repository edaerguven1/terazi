from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import Answer, Question, Score
from scoring import evaluate_choice


def score_saved_answer(
    db: Session,
    answer_id: int,
) -> tuple[int, bool]:
    answer = db.get(Answer, answer_id)

    if answer is None:
        raise ValueError("Cevap bulunamadı.")

    question = db.get(Question, answer.question_id)

    if question is None:
        raise ValueError("Soru bulunamadı.")

    if question.choices is None or len(question.choices) != 4:
        raise ValueError("Puanlama için dört seçenekli soru gerekli.")

    score, valid = evaluate_choice(
        response=answer.response_text,
        expected=question.expected_answer,
        labels="ABCD",
    )

    metrics = {
        "accuracy": float(score),
        "format_valid": float(valid),
    }

    for metric_name, value in metrics.items():
        statement = (
            insert(Score)
            .values(
                answer_id=answer.id,
                metric_name=metric_name,
                value=value,
            )
            .on_conflict_do_update(
                constraint="uq_scores_answer_metric",
                set_={"value": value},
            )
        )
        db.execute(statement)

    return score, valid
