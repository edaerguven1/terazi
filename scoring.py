import random
from statistics import quantiles


def score_choice(predicted: str, expected: str) -> int:
    return int(predicted == expected)


def parse_choice(response: str, labels: str = "ABCDE") -> str | None:
    choice = response.strip().upper()

    if len(choice) == 1 and choice in labels:
        return choice

    return None


def evaluate_choice(
    response: str,
    expected: str,
    labels: str = "ABCDE",
) -> tuple[int, bool]:
    if len(expected) != 1 or expected not in labels:
        raise ValueError("Doğru seçenek, izin verilen harflerden biri olmalı.")

    predicted = parse_choice(response, labels)

    if predicted is None:
        return 0, False

    return score_choice(predicted, expected), True


def summarize_results(
    results: list[tuple[int, bool]],
) -> dict[str, int | float]:
    if not results:
        raise ValueError("Özet için en az bir sonuç gerekli.")

    total = len(results)
    correct = sum(score for score, _ in results)
    invalid = sum(not valid for _, valid in results)

    return {
        "total": total,
        "correct": correct,
        "invalid": invalid,
        "accuracy": correct / total,
        "invalid_rate": invalid / total,
    }


def rotate_choices(
    choices: list[str],
    correct_index: int,
    shift: int,
) -> tuple[list[str], int]:
    if len(choices) < 2:
        raise ValueError("En az iki seçenek gerekli.")

    if not 0 <= correct_index < len(choices):
        raise ValueError("Doğru seçenek indeksi geçersiz.")

    shift = shift % len(choices)

    rotated = choices[shift:] + choices[:shift]
    new_correct_index = (correct_index - shift) % len(choices)

    return rotated, new_correct_index


def bootstrap_accuracy_interval(
    scores: list[int],
    repetitions: int = 2000,
    seed: int = 42,
) -> tuple[float, float]:
    if len(scores) < 2:
        raise ValueError("En az iki soru puanı gerekli.")

    if any(score not in (0, 1) for score in scores):
        raise ValueError("Puanlar yalnızca 0 veya 1 olabilir.")

    if repetitions < 100:
        raise ValueError("En az 100 tekrar gerekli.")

    rng = random.Random(seed)
    sample_size = len(scores)
    accuracies = []

    for _ in range(repetitions):
        sample = rng.choices(scores, k=sample_size)
        accuracy = sum(sample) / sample_size
        accuracies.append(accuracy)

    boundaries = quantiles(accuracies, n=40, method="inclusive")

    return boundaries[0], boundaries[-1]


def bootstrap_grouped_accuracy_interval(
    groups: list[list[int]],
    repetitions: int = 2000,
    seed: int = 42,
) -> tuple[float, float]:
    if len(groups) < 2:
        raise ValueError("En az iki bağımsız metin grubu gerekli.")

    if any(not group for group in groups):
        raise ValueError("Soru grupları boş olamaz.")

    if any(score not in (0, 1) for group in groups for score in group):
        raise ValueError("Puanlar yalnızca 0 veya 1 olabilir.")

    if repetitions < 100:
        raise ValueError("En az 100 tekrar gerekli.")

    rng = random.Random(seed)
    accuracies = []

    for _ in range(repetitions):
        sampled_groups = rng.choices(groups, k=len(groups))

        correct = sum(sum(group) for group in sampled_groups)
        total = sum(len(group) for group in sampled_groups)

        accuracies.append(correct / total)

    boundaries = quantiles(accuracies, n=40, method="inclusive")

    return boundaries[0], boundaries[-1]
