from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from benchmark_data import ReadingQuestion
from models import Benchmark, Question
from morphology_data import (
    convert_turkmorfbench_record,
    get_morphology_instruction,
)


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


def import_morphology_records(
    db: Session,
    benchmark_id: int,
    records: list[dict[str, Any]],
    package_version: str,
) -> tuple[int, int]:
    if db.get(Benchmark, benchmark_id) is None:
        raise ValueError("Kıyaslama seti bulunamadı.")

    other_type_id = db.scalar(
        select(Question.id)
        .where(
            Question.benchmark_id == benchmark_id,
            Question.task_type != "morphology",
        )
        .limit(1)
    )
    if other_type_id is not None:
        raise ValueError("Bu sette farklı türde sorular bulunuyor.")

    inserted = 0
    skipped = 0

    for record in records:
        source_id = f"turkmorfbench:{package_version}:cekirdek:{record['kimlik']}"
        question = convert_turkmorfbench_record(record, source_id)
        instruction = get_morphology_instruction(question)
        labels = "ABCDE"[: len(question.choices)]

        statement = (
            insert(Question)
            .values(
                benchmark_id=benchmark_id,
                question_text=instruction,
                expected_answer=labels[question.correct_index],
                choices=list(question.choices),
                source_id=question.source_id,
                task_type="morphology",
                source_data=record,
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
