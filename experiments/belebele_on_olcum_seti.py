import random

from sqlalchemy import select

from benchmark_data import ReadingQuestion
from benchmark_import import import_reading_questions
from database import SessionLocal
from models import Benchmark, Question

SEED = 42
SAMPLE_SIZE = 40
SOURCE_BENCHMARK_ID = 6
PILOT_BENCHMARK_ID = 7
TARGET_NAME = "Belebele Türkçe ön ölçüm — 40 metin — seed 42"


def main() -> None:
    with SessionLocal.begin() as db:
        pilot_passages = set(
            db.scalars(
                select(Question.passage).where(
                    Question.benchmark_id == PILOT_BENCHMARK_ID
                )
            ).all()
        )

        if len(pilot_passages) != 4 or None in pilot_passages:
            raise ValueError("Dışlanacak dört deneme metni bulunamadı.")

        source_questions = db.scalars(
            select(Question)
            .where(Question.benchmark_id == SOURCE_BENCHMARK_ID)
            .order_by(Question.source_id)
        ).all()

        groups = {}

        for question in source_questions:
            if (
                not question.passage
                or question.choices is None
                or len(question.choices) != 4
                or not question.source_id
                or question.expected_answer not in ("A", "B", "C", "D")
            ):
                raise ValueError("Kaynak sorunun alanları geçersiz.")

            if question.passage not in pilot_passages:
                groups.setdefault(question.passage, []).append(question)

        if len(groups) < SAMPLE_SIZE:
            raise ValueError("Yeterli sayıda farklı metin bulunamadı.")

        rng = random.Random(SEED)
        selected_passages = rng.sample(sorted(groups), SAMPLE_SIZE)

        selected = []

        for passage in selected_passages:
            candidates = sorted(
                groups[passage],
                key=lambda question: question.source_id,
            )
            question = rng.choice(candidates)

            selected.append(
                ReadingQuestion(
                    source_id=question.source_id,
                    passage=question.passage,
                    question=question.question_text,
                    choices=tuple(question.choices),
                    correct_index="ABCD".index(question.expected_answer),
                )
            )

        target = db.scalars(
            select(Benchmark).where(Benchmark.name == TARGET_NAME)
        ).one_or_none()

        if target is None:
            target = Benchmark(
                name=TARGET_NAME,
                description=(
                    "Belebele Türkçe kaynak seti 6. Deneme seti 7'nin "
                    "metinleri dışlandı. Seed 42 ile 40 metin ve her "
                    "metinden bir soru seçildi. Orijinal seçenek sırası."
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

    print("Ön ölçüm seti ID:", benchmark_id)
    print("Seçilen soru:", len(selected))
    print("Farklı metin:", len({question.passage for question in selected}))
    print("Eklenen:", inserted)
    print("Atlanan:", skipped)


if __name__ == "__main__":
    main()
