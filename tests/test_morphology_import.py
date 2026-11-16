import pytest
from sqlalchemy import select

from benchmark_import import import_morphology_records
from models import Benchmark, Question


def test_import_morphology_preserves_source_and_skips_duplicates(db_session):
    benchmark = Benchmark(name="Morfoloji test seti")
    db_session.add(benchmark)
    db_session.flush()

    record = {
        "kimlik": "06e56260f0cb",
        "kova": "istisna_ozel_ad",
        "gorev": "yonelme",
        "govde": "Kırık",
        "altin": "Kırık'a",
        "celdirici": {"kesme_yok": "Kırıka"},
        "secenek": ["Kırık'e", "Kırık'a", "Kırıka"],
        "altin_sira": 1,
        "gercek": True,
        "okunus": None,
    }

    counts = import_morphology_records(
        db_session,
        benchmark.id,
        [record],
        package_version="3.8.0",
    )

    assert counts == (1, 0)

    question = db_session.scalar(
        select(Question).where(Question.benchmark_id == benchmark.id)
    )

    assert question is not None
    assert question.task_type == "morphology"
    assert question.passage is None
    assert question.choices == record["secenek"]
    assert question.expected_answer == "B"
    assert question.source_data == record
    assert question.source_id == ("turkmorfbench:3.8.0:cekirdek:06e56260f0cb")

    counts = import_morphology_records(
        db_session,
        benchmark.id,
        [record],
        package_version="3.8.0",
    )

    assert counts == (0, 1)


def test_import_morphology_rejects_reading_benchmark(db_session):
    benchmark = Benchmark(name="Okuma test seti")
    db_session.add(benchmark)
    db_session.flush()

    db_session.add(
        Question(
            benchmark_id=benchmark.id,
            question_text="Türkiye'nin başkenti neresidir?",
            expected_answer="Ankara",
            task_type="reading",
        )
    )
    db_session.flush()

    record = {
        "kimlik": "test-morphology",
        "kova": "istisna_ozel_ad",
        "gorev": "yonelme",
        "govde": "Kırık",
        "altin": "Kırık'a",
        "secenek": ["Kırık'e", "Kırık'a", "Kırıka"],
        "altin_sira": 1,
        "gercek": True,
    }

    with pytest.raises(ValueError, match="farklı türde sorular"):
        import_morphology_records(
            db_session,
            benchmark.id,
            [record],
            package_version="3.8.0",
        )
