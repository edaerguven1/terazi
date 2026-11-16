import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from benchmark_data import convert_belebele_record, rotate_reading_question
from benchmark_import import import_reading_questions
from models import Benchmark, Question


@pytest.fixture
def record():
    return {
        "flores_passage": "Ankara, Türkiye'nin başkentidir.",
        "question": "Türkiye'nin başkenti neresidir?",
        "mc_answer1": "İstanbul",
        "mc_answer2": "Ankara",
        "mc_answer3": "İzmir",
        "mc_answer4": "Bursa",
        "correct_answer_num": "2",
    }


def test_convert_belebele_record(record):
    question = convert_belebele_record(record, source_id="deneme:0")

    assert question.source_id == "deneme:0"
    assert question.passage == record["flores_passage"]
    assert question.question == record["question"]
    assert question.choices == ("İstanbul", "Ankara", "İzmir", "Bursa")
    assert question.correct_index == 1
    assert question.choices[question.correct_index] == "Ankara"


@pytest.mark.parametrize(
    "field",
    ["flores_passage", "question", "mc_answer1", "mc_answer4"],
)
def test_convert_rejects_blank_fields(record, field):
    record[field] = "   "

    with pytest.raises(ValueError):
        convert_belebele_record(record, source_id="deneme:0")


@pytest.mark.parametrize("answer", ["0", "5", "yanlış"])
def test_convert_rejects_invalid_answer_number(record, answer):
    record["correct_answer_num"] = answer

    with pytest.raises(ValueError):
        convert_belebele_record(record, source_id="deneme:0")


def test_converted_question_can_be_saved(db_session, record):
    converted = convert_belebele_record(
        record,
        source_id="deneme:0",
    )

    benchmark = Benchmark(name="Veri yükleme testi")
    db_session.add(benchmark)
    db_session.flush()

    question = Question(
        benchmark_id=benchmark.id,
        question_text=converted.question,
        expected_answer="ABCD"[converted.correct_index],
        passage=converted.passage,
        choices=list(converted.choices),
        source_id=converted.source_id,
    )

    db_session.add(question)
    db_session.flush()

    question_id = question.id
    db_session.expire_all()

    saved = db_session.get(Question, question_id)

    assert saved is not None
    assert saved.question_text == converted.question
    assert saved.expected_answer == "B"
    assert saved.passage == converted.passage
    assert saved.choices == ["İstanbul", "Ankara", "İzmir", "Bursa"]
    assert saved.source_id == "deneme:0"


def test_duplicate_source_in_same_benchmark_is_rejected(db_session):
    benchmark = Benchmark(name="Tekrarlı soru testi")
    db_session.add(benchmark)
    db_session.flush()

    first = Question(
        benchmark_id=benchmark.id,
        question_text="Deneme sorusu?",
        expected_answer="A",
        source_id="deneme:0",
    )
    db_session.add(first)
    db_session.flush()

    with pytest.raises(IntegrityError) as error, db_session.begin_nested():
        duplicate = Question(
            benchmark_id=benchmark.id,
            question_text="Deneme sorusu?",
            expected_answer="A",
            source_id="deneme:0",
        )
        db_session.add(duplicate)
        db_session.flush()

    assert error.value.orig.diag.constraint_name == "uq_questions_benchmark_source"


def test_import_skips_existing_question(db_session, record):
    benchmark = Benchmark(name="İçe aktarma testi")
    db_session.add(benchmark)
    db_session.flush()

    question = convert_belebele_record(record, source_id="deneme:0")

    first_result = import_reading_questions(
        db_session,
        benchmark.id,
        [question],
    )
    second_result = import_reading_questions(
        db_session,
        benchmark.id,
        [question],
    )

    assert first_result == (1, 0)
    assert second_result == (0, 1)

    count = db_session.scalar(
        select(func.count())
        .select_from(Question)
        .where(Question.benchmark_id == benchmark.id)
    )

    assert count == 1


@pytest.mark.parametrize(
    ("shift", "expected_index"),
    [(0, 1), (1, 0), (2, 3), (3, 2)],
)
def test_rotated_question_preserves_correct_answer(
    record,
    shift,
    expected_index,
):
    original = convert_belebele_record(record, source_id="deneme:0")

    rotated = rotate_reading_question(original, shift)

    assert rotated.correct_index == expected_index
    assert rotated.choices[rotated.correct_index] == "Ankara"
    assert rotated.source_id == f"deneme:0:rotation:{shift}"

    assert rotated.passage == original.passage
    assert rotated.question == original.question

    assert original.correct_index == 1
    assert original.choices == ("İstanbul", "Ankara", "İzmir", "Bursa")
