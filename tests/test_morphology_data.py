import pytest

from morphology_data import (
    MorphologyQuestion,
    convert_turkmorfbench_record,
    get_morphology_instruction,
)


def test_convert_turkmorfbench_preserves_question():
    record = {
        "kimlik": "06e56260f0cb",
        "kova": "istisna_ozel_ad",
        "gorev": "yonelme",
        "govde": "Kırık",
        "altin": "Kırık'a",
        "secenek": ["Kırık'e", "Kırık'a", "Kırıka", "Kırığ'a"],
        "altin_sira": 1,
        "gercek": True,
        "okunus": None,
    }
    source_id = "turkmorfbench:3.8.0:cekirdek:06e56260f0cb"

    question = convert_turkmorfbench_record(record, source_id)

    assert question.source_id == source_id
    assert question.category == "istisna_ozel_ad"
    assert question.task == "yonelme"
    assert question.stem == "Kırık"
    assert question.choices == (
        "Kırık'e",
        "Kırık'a",
        "Kırıka",
        "Kırığ'a",
    )
    assert question.correct_index == 1
    assert question.choices[question.correct_index] == "Kırık'a"
    assert question.is_real is True
    assert question.pronunciation is None


@pytest.mark.parametrize(
    "choices",
    [
        ["Kırık'e", "Kırık'a", "Kırıka"],
        ["Kırık'e", "Kırık'a", "Kırıka", "Kırığ'a", "Kırık'ı"],
    ],
)
def test_convert_turkmorfbench_accepts_variable_choices(choices):
    record = {
        "kova": "istisna_ozel_ad",
        "gorev": "yonelme",
        "govde": "Kırık",
        "altin": "Kırık'a",
        "secenek": choices,
        "altin_sira": 1,
        "gercek": True,
    }

    question = convert_turkmorfbench_record(record, "test:variable")

    assert question.choices == tuple(choices)
    assert question.correct_index == 1
    assert question.pronunciation is None


@pytest.mark.parametrize(
    ("correct_index", "gold", "message"),
    [
        (-1, "Kırık'a", "konumu geçersiz"),
        (True, "Kırık'a", "konumu geçersiz"),
        (1, "Kırıka", "altın cevap eşleşmiyor"),
    ],
)
def test_convert_turkmorfbench_rejects_invalid_gold(
    correct_index,
    gold,
    message,
):
    record = {
        "kova": "istisna_ozel_ad",
        "gorev": "yonelme",
        "govde": "Kırık",
        "altin": gold,
        "secenek": ["Kırık'e", "Kırık'a", "Kırıka"],
        "altin_sira": correct_index,
        "gercek": True,
    }

    with pytest.raises(ValueError, match=message):
        convert_turkmorfbench_record(record, "test:invalid")


@pytest.mark.parametrize(
    ("category", "task"),
    [
        ("ad_cekimi", "yonelme"),
        ("istisna_ozel_ad", "belirtme"),
    ],
)
def test_instruction_rejects_unsupported_tasks(category, task):
    question = MorphologyQuestion(
        source_id="test:unsupported",
        category=category,
        task=task,
        stem="Kırık",
        choices=("Kırık'e", "Kırık'a", "Kırıka"),
        correct_index=1,
        is_real=True,
    )

    with pytest.raises(ValueError, match="istem açıklaması tanımlı değil"):
        get_morphology_instruction(question)


def test_instruction_supports_proper_noun_dative():
    question = MorphologyQuestion(
        source_id="test:supported",
        category="istisna_ozel_ad",
        task="yonelme",
        stem="Kırık",
        choices=("Kırık'e", "Kırık'a", "Kırıka"),
        correct_index=1,
        is_real=True,
    )

    assert get_morphology_instruction(question) == (
        "Verilen özel ada yönelme hâli eki getir."
    )
