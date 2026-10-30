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
