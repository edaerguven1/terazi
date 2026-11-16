import pytest

from scoring import (
    bootstrap_accuracy_interval,
    bootstrap_grouped_accuracy_interval,
    evaluate_choice,
    evaluate_leading_choice,
    parse_choice,
    parse_leading_choice,
    rotate_choices,
    score_choice,
    summarize_results,
)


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


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (" B ", "B"),
        ("B) Ankara", "B"),
        ("b. Ankara", "B"),
        ("B)", "B"),
        ("A veya B", None),
        ("B) Ankara\nD) Bursa", None),
        ("B) Ankara; A veya B olabilir.", None),
        ("Cevap: B", None),
        ("B.Ankara", None),
    ],
)
def test_parse_leading_choice_accepts_only_unambiguous_leading_selection(
    response, expected
):
    assert parse_leading_choice(response) == expected


def test_evaluate_leading_choice_separates_selection_and_strict_format():
    assert evaluate_leading_choice("B) Ankara", "B", "ABCD") == (
        1,
        True,
        False,
    )
    assert evaluate_leading_choice("B", "B", "ABCD") == (1, True, True)
    assert evaluate_leading_choice("A veya B", "B", "ABCD") == (
        0,
        False,
        False,
    )


def test_summarize_results_counts_invalid_answers_in_total():
    results = [(1, True), (0, True), (0, False), (1, True)]

    assert summarize_results(results) == {
        "total": 4,
        "correct": 2,
        "invalid": 1,
        "accuracy": 0.5,
        "invalid_rate": 0.25,
    }


def test_summarize_results_all_correct():
    summary = summarize_results([(1, True), (1, True)])

    assert summary["accuracy"] == 1.0
    assert summary["invalid_rate"] == 0.0


def test_summarize_results_all_invalid():
    summary = summarize_results([(0, False), (0, False)])

    assert summary["accuracy"] == 0.0
    assert summary["invalid_rate"] == 1.0


def test_summarize_results_rejects_empty_input():
    with pytest.raises(ValueError):
        summarize_results([])


@pytest.mark.parametrize("shift", [0, 1, 2, 3, 4, 5, -1])
def test_rotation_preserves_correct_answer(shift):
    choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]

    rotated, correct_index = rotate_choices(choices, 1, shift)

    assert rotated[correct_index] == "Ankara"
    assert sorted(rotated) == sorted(choices)
    assert choices == ["İstanbul", "Ankara", "İzmir", "Bursa"]


def test_rotation_moves_choices_left():
    rotated, correct_index = rotate_choices(
        ["İstanbul", "Ankara", "İzmir", "Bursa"],
        correct_index=1,
        shift=1,
    )

    assert rotated == ["Ankara", "İzmir", "Bursa", "İstanbul"]
    assert correct_index == 0


@pytest.mark.parametrize("choices", [[], ["Ankara"]])
def test_rotation_rejects_too_few_choices(choices):
    with pytest.raises(ValueError):
        rotate_choices(choices, 0, 1)


@pytest.mark.parametrize("correct_index", [-1, 4])
def test_rotation_rejects_invalid_correct_index(correct_index):
    with pytest.raises(ValueError):
        rotate_choices(["İstanbul", "Ankara", "İzmir", "Bursa"], correct_index, 1)


def test_bootstrap_is_reproducible():
    scores = [1, 0, 1, 1, 0, 1, 0, 1, 1, 0]

    first = bootstrap_accuracy_interval(scores, seed=42)
    second = bootstrap_accuracy_interval(scores, seed=42)

    assert first == second


def test_bootstrap_interval_has_valid_bounds():
    scores = [1, 0, 1, 1, 0, 1, 0, 1, 1, 0]

    lower, upper = bootstrap_accuracy_interval(scores)

    assert 0 <= lower < upper <= 1


@pytest.mark.parametrize(
    ("scores", "expected"),
    [
        ([1, 1, 1], (1.0, 1.0)),
        ([0, 0, 0], (0.0, 0.0)),
    ],
)
def test_bootstrap_with_identical_scores(scores, expected):
    assert bootstrap_accuracy_interval(scores) == expected


@pytest.mark.parametrize("scores", [[], [1], [0, 2], [-1, 1]])
def test_bootstrap_rejects_invalid_scores(scores):
    with pytest.raises(ValueError):
        bootstrap_accuracy_interval(scores)


def test_bootstrap_rejects_too_few_repetitions():
    with pytest.raises(ValueError):
        bootstrap_accuracy_interval([0, 1], repetitions=99)


def test_grouped_bootstrap_preserves_question_groups():
    groups = [[1, 0], [1, 0], [1, 0]]

    lower, upper = bootstrap_grouped_accuracy_interval(groups)

    assert lower == 0.5
    assert upper == 0.5


def test_grouped_bootstrap_is_reproducible():
    groups = [[1, 1], [0, 0], [1, 0]]

    first = bootstrap_grouped_accuracy_interval(groups, seed=42)
    second = bootstrap_grouped_accuracy_interval(groups, seed=42)

    assert first == second


@pytest.mark.parametrize(
    "groups",
    [
        [],
        [[1, 0]],
        [[1], []],
        [[1], [2]],
    ],
)
def test_grouped_bootstrap_rejects_invalid_groups(groups):
    with pytest.raises(ValueError):
        bootstrap_grouped_accuracy_interval(groups)


def test_grouped_bootstrap_rejects_too_few_repetitions():
    with pytest.raises(ValueError):
        bootstrap_grouped_accuracy_interval(
            [[1], [0]],
            repetitions=99,
        )
