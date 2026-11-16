def estimate_cost(
    input_tokens: int,
    output_tokens: int,
    input_price_per_million: float,
    output_price_per_million: float,
) -> float:
    input_cost = input_tokens / 1_000_000 * input_price_per_million
    output_cost = output_tokens / 1_000_000 * output_price_per_million

    return input_cost + output_cost


if __name__ == "__main__":
    cost = estimate_cost(
        input_tokens=20_000,
        output_tokens=5_000,
        input_price_per_million=2.0,
        output_price_per_million=8.0,
    )

    print(f"Tahmini maliyet: {cost:.4f} USD")
    print("Fiyatlar örnektir; gerçek bir sağlayıcı fiyatı değildir.")
