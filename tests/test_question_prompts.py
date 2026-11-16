import pytest

from models import Question
from question_prompts import build_question_prompt


@pytest.fixture
def morphology_question():
    record = {
        "kova": "istisna_ozel_ad",
        "gorev": "yonelme",
        "govde": "Kırık",
        "altin": "Kırık'a",
        "secenek": ["Kırık'e", "Kırık'a", "Kırıka"],
        "altin_sira": 1,
        "gercek": True,
    }

    return Question(
        task_type="morphology",
        question_text="Verilen özel ada yönelme hâli eki getir.",
        expected_answer="B",
        choices=list(record["secenek"]),
        source_id="test:proper-noun",
        source_data=record,
    )


def test_build_prompt_for_morphology_question(morphology_question):
    prompt = build_question_prompt(morphology_question)

    assert "Gövde: Kırık" in prompt
    assert "Görev: Verilen özel ada yönelme hâli eki getir." in prompt
    assert "A) Kırık'e\nB) Kırık'a\nC) Kırıka" in prompt
    assert "Yalnızca şu harflerden birini yaz: A, B, C." in prompt


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("expected_answer", "A"),
        ("choices", ["Kırıka", "Kırık'a", "Kırık'e"]),
        ("question_text", "Başka bir görev açıklaması."),
    ],
)
def test_prompt_rejects_source_mismatch(morphology_question, field, value):
    setattr(morphology_question, field, value)

    with pytest.raises(ValueError, match="kaynak verisiyle eşleşmiyor"):
        build_question_prompt(morphology_question)


@pytest.mark.parametrize(
    ("category", "task", "stem", "pronunciation", "choices", "instruction"),
    [
        (
            "istisna_kisaltma",
            "tamlayan",
            "A2",
            "aiki",
            ["A2'ın", "A2'nin", "A2'nın"],
            "Verilen kısaltmaya tamlayan hâli eki getir.",
        ),
        (
            "istisna_sayi",
            "yonelme",
            "592",
            "beş yüz doksan iki",
            ["592'a", "592'ye", "592'ya"],
            "Verilen sayıya yönelme hâli eki getir.",
        ),
    ],
)
def test_prompt_preserves_source_pronunciation(
    category, task, stem, pronunciation, choices, instruction
):
    record = {
        "kova": category,
        "gorev": task,
        "govde": stem,
        "altin": choices[1],
        "secenek": choices,
        "altin_sira": 1,
        "gercek": True,
        "okunus": pronunciation,
    }
    question = Question(
        task_type="morphology",
        question_text=instruction,
        expected_answer="B",
        choices=choices,
        source_id="test:pronunciation",
        source_data=record,
    )

    prompt = build_question_prompt(question)

    assert f"Görev: {instruction}\n" in prompt
    assert f"Gövde: {stem}\n" in prompt
    assert f"Okunuş: {pronunciation}\n" in prompt
    assert f"B) {choices[1]}" in prompt
