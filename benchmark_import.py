from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from benchmark_data import ReadingQuestion
from models import Benchmark, Question


def import_reading_questions(
    db: Session,
    benchmark_id: int,
    questions: list[ReadingQuestion],
) -> tuple[int, int]:
    if db.get(Benchmark, benchmark_id) is None:
        raise ValueError("Kıyaslama seti bulunamadı.")

    inserted = 0
    skipped = 0

    for question in questions:
        statement = (
            insert(Question)
            .values(
                benchmark_id=benchmark_id,
                question_text=question.question,
                expected_answer="ABCD"[question.correct_index],
                passage=question.passage,
                choices=list(question.choices),
                source_id=question.source_id,
            )
            .on_conflict_do_nothing(constraint="uq_questions_benchmark_source")
            .returning(Question.id)
        )

        question_id = db.scalar(statement)

        if question_id is None:
            skipped += 1
        else:
            inserted += 1

    return inserted, skipped
