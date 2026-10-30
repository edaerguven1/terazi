import pytest

from prompts import build_reading_prompt


def test_reading_prompt_contains_passage_question_and_options():
    prompt = build_reading_prompt(
        passage="Deneme metni burada.",
        question="Deneme sorusu?",
        choices=["Birinci", "İkinci", "Üçüncü", "Dördüncü"],
    )

    assert "Deneme metni burada." in prompt
    assert "Deneme sorusu?" in prompt
    assert "A) Birinci" in prompt
    assert "B) İkinci" in prompt
    assert "C) Üçüncü" in prompt
    assert "D) Dördüncü" in prompt
    assert prompt.endswith("Cevap:")


@pytest.mark.parametrize(
    ("passage", "question", "choices"),
    [
        ("", "Soru?", ["Bir", "İki", "Üç", "Dört"]),
        ("Metin", "   ", ["Bir", "İki", "Üç", "Dört"]),
        ("Metin", "Soru?", ["Bir", "İki", "Üç"]),
        ("Metin", "Soru?", ["Bir", "İki", "Üç", "   "]),
    ],
)
def test_reading_prompt_rejects_incomplete_input(passage, question, choices):
    with pytest.raises(ValueError):
        build_reading_prompt(passage, question, choices)
