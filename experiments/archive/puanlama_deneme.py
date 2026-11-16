from scoring import (
    bootstrap_accuracy_interval,
    evaluate_choice,
    summarize_results,
)


def main() -> None:
    examples = [
        ("B", "B"),
        ("C", "B"),
        ("A veya B", "B"),
        (" a ", "A"),
    ]

    results = []

    for response, expected in examples:
        result = evaluate_choice(response, expected)
        results.append(result)

        print(
            f"Cevap: {response!r} | Doğru: {expected} | "
            f"Puan: {result[0]} | Geçerli: {result[1]}"
        )

    summary = summarize_results(results)

    print(f"\nToplam soru: {summary['total']}")
    print(f"Doğruluk: %{summary['accuracy'] * 100:.1f}")
    print(f"Geçersiz yanıt oranı: %{summary['invalid_rate'] * 100:.1f}")

    scores = [score for score, _ in results]
    lower, upper = bootstrap_accuracy_interval(scores)

    print(f"%95 bootstrap güven aralığı: %{lower * 100:.1f}–%{upper * 100:.1f}")
    print("Bu dört örnek yalnızca kod denemesidir; model başarımı ölçümü değildir.")


if __name__ == "__main__":
    main()
