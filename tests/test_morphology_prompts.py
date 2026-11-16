import pytest

from prompts import build_morphology_prompt


@pytest.mark.parametrize(
    ("choices", "allowed_letters", "last_option"),
    [
        (
            ("Kırık'e", "Kırık'a", "Kırıka"),
            "A, B, C",
            "C) Kırıka",
        ),
        (
            ("Kırık'e", "Kırık'a", "Kırıka", "Kırığ'a", "Kırık'ı"),
            "A, B, C, D, E",
            "E) Kırık'ı",
        ),
    ],
)
def test_morphology_prompt_matches_choice_count(
    choices,
    allowed_letters,
    last_option,
):
    prompt = build_morphology_prompt(
        stem="Kırık",
        instruction="Verilen özel ada yönelme hâli eki getir.",
        choices=choices,
    )

    assert f"Yalnızca şu harflerden birini yaz: {allowed_letters}." in prompt
    assert "Görev: Verilen özel ada yönelme hâli eki getir." in prompt
    assert "Gövde: Kırık" in prompt
    assert "A) Kırık'e\nB) Kırık'a\nC) Kırıka" in prompt
    assert last_option in prompt
    assert prompt.endswith("Cevap:")
