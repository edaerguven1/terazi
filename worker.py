import argparse
import os
import time

from database import SessionLocal
from evaluation_runner import evaluate_run
from logging_config import configure_logging
from model_client import AigencyClient
from run_validation import RunConfigurationError


def main(watch: bool = False) -> None:
    configure_logging()

    client = AigencyClient(
        base_url=os.environ["AIGENCY_BASE_URL"],
        token=os.environ["AIGENCY_API_TOKEN"],
        assistant_id=int(os.environ["AIGENCY_ASSISTANT_ID"]),
    )

    if watch:
        print("Kuyruk dinleniyor. İş yokken 2 saniye beklenecek.")

    while True:
        try:
            answer_ids = evaluate_run(
                session_factory=SessionLocal,
                client=client,
            )
        except RunConfigurationError as exc:
            if not watch:
                raise

            print(f"Geçersiz koşu atlandı: {exc}", flush=True)
            continue

        if answer_ids:
            print("Koşu tamamlandı.")
            print("İşlenen cevap sayısı:", len(answer_ids))
        elif not watch:
            print("Bu asistan için kuyrukta uygun iş yok.")

        if not watch:
            return

        if not answer_ids:
            time.sleep(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()

    main(watch=args.watch)
