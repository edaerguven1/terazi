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
