import pytest

from benchmark_data import convert_belebele_record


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
