from sqlalchemy import select

from benchmark_data import ReadingQuestion
from benchmark_import import import_reading_questions
from database import SessionLocal
from models import Benchmark, Question

SOURCE_BENCHMARK_ID = 6
TARGET_NAME = "Belebele Türkçe bağlantı denemesi — 4 soru"


def main() -> None:
    with SessionLocal.begin() as db:
        source_questions = db.scalars(
            select(Question)
            .where(Question.benchmark_id == SOURCE_BENCHMARK_ID)
            .order_by(Question.id)
        ).all()

        selected = []
        seen_passages = set()

        for question in source_questions:
            if not question.passage or not question.choices or not question.source_id:
                raise ValueError("Kaynak sorunun gerekli alanları eksik.")

            if question.passage in seen_passages:
                continue

            selected.append(
                ReadingQuestion(
                    source_id=question.source_id,
                    passage=question.passage,
                    question=question.question_text,
                    choices=tuple(question.choices),
                    correct_index="ABCD".index(question.expected_answer),
                )
            )
            seen_passages.add(question.passage)

            if len(selected) == 4:
                break

        if len(selected) != 4:
            raise ValueError("Dört farklı okuma metni bulunamadı.")

        target = db.scalars(
            select(Benchmark).where(Benchmark.name == TARGET_NAME)
        ).one_or_none()

        if target is None:
            target = Benchmark(
                name=TARGET_NAME,
                description=(
                    "Belebele Türkçe setinden ilk dört farklı metnin "
                    "birer sorusu. Yalnızca bağlantı denemesi; "
                    "temsili başarı ölçümü değildir."
                ),
            )
            db.add(target)
            db.flush()

        benchmark_id = target.id

        inserted, skipped = import_reading_questions(
            db,
            benchmark_id,
            selected,
        )

    print("Deneme seti ID:", benchmark_id)
    print("Eklenen:", inserted)
    print("Atlanan:", skipped)


if __name__ == "__main__":
    main()
