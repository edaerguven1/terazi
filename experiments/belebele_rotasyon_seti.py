from sqlalchemy import select

from benchmark_data import ReadingQuestion, rotate_reading_question
from benchmark_import import import_reading_questions
from database import SessionLocal
from models import Benchmark, Question

SOURCE_BENCHMARK_ID = 7
TARGET_NAME = "Belebele bağlantı denemesi — 4 soru × 4 rotasyon"


def main() -> None:
    with SessionLocal.begin() as db:
        source_questions = db.scalars(
            select(Question)
            .where(Question.benchmark_id == SOURCE_BENCHMARK_ID)
            .order_by(Question.id)
        ).all()

        if len(source_questions) != 4:
            raise ValueError("Kaynak sette tam olarak dört soru olmalı.")

        rotated_questions = []

        for question in source_questions:
            if (
                not question.passage
                or question.choices is None
                or len(question.choices) != 4
                or not question.source_id
            ):
                raise ValueError("Kaynak sorunun alanları eksik veya geçersiz.")

            original = ReadingQuestion(
                source_id=question.source_id,
                passage=question.passage,
                question=question.question_text,
                choices=tuple(question.choices),
                correct_index="ABCD".index(question.expected_answer),
            )

            for shift in range(4):
                rotated_questions.append(rotate_reading_question(original, shift))

        target = db.scalars(
            select(Benchmark).where(Benchmark.name == TARGET_NAME)
        ).one_or_none()

        if target is None:
            target = Benchmark(
                name=TARGET_NAME,
                description=(
                    "Kaynak set: 7. Her soru için sola 0, 1, 2, 3 "
                    "konum rotasyon. Yalnızca bağlantı ve sıra etkisi denemesi."
                ),
            )
            db.add(target)
            db.flush()

        benchmark_id = target.id

        inserted, skipped = import_reading_questions(
            db,
            benchmark_id,
            rotated_questions,
        )

    print("Rotasyon seti ID:", benchmark_id)
    print("Hazırlanan kayıt:", len(rotated_questions))
    print("Eklenen:", inserted)
    print("Atlanan:", skipped)


if __name__ == "__main__":
    main()
