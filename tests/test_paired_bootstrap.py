import pytest

import scoring
from scoring import bootstrap_grouped_accuracy_difference_interval


def test_identical_paired_predictions_always_have_zero_difference():
    groups = [[(1, 1), (0, 0)], [(0, 0)], [(1, 1), (1, 1)]]
    assert bootstrap_grouped_accuracy_difference_interval(groups) == (0.0, 0.0)


@pytest.mark.parametrize(
    ("pair", "expected"),
    [((0, 1), (1.0, 1.0)), ((1, 0), (-1.0, -1.0))],
)
def test_difference_is_second_minus_first(pair, expected):
    assert bootstrap_grouped_accuracy_difference_interval([[pair], [pair]]) == expected


def test_paired_interval_is_reproducible_and_bounded():
    groups = [[(1, 0), (0, 1)], [(0, 1)], [(1, 1), (1, 0)]]
    first = bootstrap_grouped_accuracy_difference_interval(groups, seed=7)
    second = bootstrap_grouped_accuracy_difference_interval(groups, seed=7)
    assert first == second
    assert -1 <= first[0] <= first[1] <= 1
    assert first[0] < first[1]


def test_swapping_models_reverses_interval_sign():
    groups = [[(1, 0), (0, 1)], [(0, 1)], [(1, 1), (0, 1)]]
    swapped = [[(second, first) for first, second in group] for group in groups]
    lower, upper = bootstrap_grouped_accuracy_difference_interval(groups, seed=9)
    assert bootstrap_grouped_accuracy_difference_interval(
        swapped, seed=9
    ) == pytest.approx((-upper, -lower))


def test_group_sampling_weights_questions_and_uses_one_shared_draw(monkeypatch):
    calls = []

    class FixedRandom:
        def __init__(self, seed):
            assert seed == 7

        def choices(self, population, k):
            calls.append(k)
            assert k == 2
            return [population[0], population[1]]

    monkeypatch.setattr(scoring.random, "Random", FixedRandom)
    groups = [[(0, 1)], [(1, 0), (1, 0), (1, 0)]]

    interval = bootstrap_grouped_accuracy_difference_interval(
        groups, repetitions=100, seed=7
    )

    # Bir kazanım ve üç kayıp: -2/4. Grup ortalamalarının ortalaması olan 0 değil.
    assert interval == (-0.5, -0.5)
    assert len(calls) == 100


@pytest.mark.parametrize(
    "groups",
    [
        [],
        [[(0, 1)]],
        [[(0, 1)], []],
        [[(0, 1)], [(1, 2)]],
        [[(0, 1)], [(1,)]],
        [[(0, 1)], [(1, 0, 1)]],
        [[(0, 1)], [None]],
        [[(0, 1)], [(True, 1)]],
        [[(0, 1)], [(1.0, 0)]],
    ],
)
def test_invalid_paired_groups_are_rejected(groups):
    with pytest.raises(ValueError):
        bootstrap_grouped_accuracy_difference_interval(groups)


@pytest.mark.parametrize("repetitions", [99, True, 100.5])
def test_invalid_repetitions_are_rejected(repetitions):
    with pytest.raises(ValueError, match="tekrar"):
        bootstrap_grouped_accuracy_difference_interval(
            [[(0, 1)], [(1, 0)]], repetitions=repetitions
        )


@pytest.mark.parametrize("seed", [True, "42", None])
def test_invalid_seed_is_rejected(seed):
    with pytest.raises(ValueError, match="Seed"):
        bootstrap_grouped_accuracy_difference_interval([[(0, 1)], [(1, 0)]], seed=seed)
