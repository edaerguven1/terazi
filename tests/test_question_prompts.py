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
