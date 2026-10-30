import pytest

from scoring import evaluate_choice, parse_choice, score_choice


def test_correct_choice_scores_one():
    assert score_choice("B", "B") == 1


def test_wrong_choice_scores_zero():
    assert score_choice("C", "B") == 0


@pytest.mark.parametrize("response", ["B", "b", " B ", "\nB\n"])
def test_parse_choice_accepts_single_letter(response):
    assert parse_choice(response) == "B"


@pytest.mark.parametrize(
    "response",
    ["", "   ", "A veya B", "Cevap B.", "F", "AB"],
)
def test_parse_choice_rejects_invalid_response(response):
    assert parse_choice(response) is None


def test_parse_choice_respects_available_options():
    assert parse_choice("E", labels="ABCD") is None


@pytest.mark.parametrize(
    ("response", "expected", "result"),
    [
        (" B ", "B", (1, True)),
        ("C", "B", (0, True)),
        ("A veya B", "B", (0, False)),
        ("", "B", (0, False)),
        ("E", "B", (0, True)),
    ],
)
def test_evaluate_choice(response, expected, result):
    assert evaluate_choice(response, expected) == result


@pytest.mark.parametrize("expected", ["", "F", "AB"])
def test_evaluate_choice_rejects_invalid_expected_answer(expected):
    with pytest.raises(ValueError):
        evaluate_choice("B", expected)


def test_evaluate_choice_respects_available_options():
    assert evaluate_choice("E", "B", labels="ABCD") == (0, False)
