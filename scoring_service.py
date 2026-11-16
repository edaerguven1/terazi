from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import Answer, Question, Run, Score
from scoring import evaluate_choice, evaluate_leading_choice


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

    if question.task_type == "reading":
        if not isinstance(question.choices, list) or len(question.choices) != 4:
            raise ValueError("Puanlama için dört seçenekli soru gerekli.")

        labels = "ABCD"

    elif question.task_type == "morphology":
        if (
            not isinstance(question.choices, list)
            or not 3 <= len(question.choices) <= 5
        ):
            raise ValueError("Morfoloji puanlaması için üç ile beş seçenek gerekli.")

        labels = "ABCDE"[: len(question.choices)]

    else:
        raise ValueError("Desteklenmeyen soru türü.")

    run = db.get(Run, answer.run_id)
    if run is None:
        raise ValueError("Koşu bulunamadı.")

    parser_rule = (run.settings or {}).get("parser_rule", "single-letter-v1")
    if parser_rule == "single-letter-v1":
        score, extractable = evaluate_choice(
            response=answer.response_text,
            expected=question.expected_answer,
            labels=labels,
        )
        metrics = {
            "accuracy": float(score),
            "format_valid": float(extractable),
        }
    elif parser_rule == "leading-choice-v2":
        score, extractable, strict_format_valid = evaluate_leading_choice(
            response=answer.response_text,
            expected=question.expected_answer,
            labels=labels,
        )
        metrics = {
            "accuracy": float(score),
            "format_valid": float(strict_format_valid),
            "selection_extractable": float(extractable),
        }
    else:
        raise ValueError("Desteklenmeyen cevap ayrıştırma kuralı.")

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

    return score, extractable
