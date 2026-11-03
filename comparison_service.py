from sqlalchemy import select
from sqlalchemy.orm import Session

from evaluation_report import get_run_confidence_interval, summarize_run
from models import Answer, Run


def validate_comparison(first: Run, second: Run) -> None:
    if first.status != "completed" or second.status != "completed":
        raise ValueError("Karşılaştırma için iki koşu da tamamlanmış olmalı.")

    if first.benchmark_id != second.benchmark_id:
        raise ValueError("Karşılaştırılacak koşular aynı kıyaslama setini kullanmalı.")
    if not first.settings or not second.settings:
        raise ValueError(
            "Karşılaştırma için iki koşunun da yöntem ayarları kayıtlı olmalı."
        )
    if first.settings != second.settings:
        raise ValueError("Karşılaştırılacak koşuların yöntem ayarları eşleşmeli.")


def validate_answered_questions(
    db: Session,
    first: Run,
    second: Run,
) -> None:
    first_question_ids = set(
        db.scalars(select(Answer.question_id).where(Answer.run_id == first.id)).all()
    )
    second_question_ids = set(
        db.scalars(select(Answer.question_id).where(Answer.run_id == second.id)).all()
    )

    if not first_question_ids or first_question_ids != second_question_ids:
        raise ValueError("Koşuların cevaplanan soru kapsamı eşleşmeli ve boş olmamalı.")


def get_comparable_runs(
    db: Session,
    first_run_id: int,
    second_run_id: int,
) -> tuple[Run, Run]:
    if first_run_id == second_run_id:
        raise ValueError("Karşılaştırma için iki farklı koşu seçilmeli.")

    first = db.get(Run, first_run_id)
    second = db.get(Run, second_run_id)

    if first is None or second is None:
        raise ValueError("Karşılaştırılacak koşulardan biri bulunamadı.")

    validate_comparison(first, second)
    validate_answered_questions(db, first, second)

    return first, second


def compare_runs(
    db: Session,
    first_run_id: int,
    second_run_id: int,
) -> dict[str, object]:
    first, second = get_comparable_runs(
        db,
        first_run_id,
        second_run_id,
    )

    reports = []

    for run in (first, second):
        reports.append(
            {
                "run_id": run.id,
                "model_id": run.model_id,
                **summarize_run(db, run.id),
                "confidence_interval": get_run_confidence_interval(db, run.id),
            }
        )

    return {
        "first": reports[0],
        "second": reports[1],
        "settings": first.settings,
    }
