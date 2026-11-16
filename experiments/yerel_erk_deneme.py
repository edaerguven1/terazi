import time

from local_model_client import LocalModelClient


def main() -> None:
    client = LocalModelClient(
        base_url="http://127.0.0.1:8081",
        model_identifier="erk-14b-q4_k_m",
    )

    started_at = time.perf_counter()

    result = client.ask("Türkiye'nin başkenti neresidir? Yalnızca şehir adını yaz.")

    print("Ham cevap:", repr(result["message"]))
    print("Süre:", round(time.perf_counter() - started_at, 2), "saniye")


if __name__ == "__main__":
    main()
