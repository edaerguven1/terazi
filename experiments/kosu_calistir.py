import argparse
import os

from database import SessionLocal
from evaluation_report import (
    get_run_confidence_interval,
    get_run_results,
    summarize_run,
)
from evaluation_runner import evaluate_run
from logging_config import configure_logging
from model_client import AigencyClient
from models import Run


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", type=int, required=True)
    args = parser.parse_args()

    with SessionLocal() as db:
        run = db.get(Run, args.run_id)

        if run is None:
            raise ValueError("Koşu bulunamadı.")

        status = run.status

    if status != "completed":
        client = AigencyClient(
            base_url=os.environ["AIGENCY_BASE_URL"],
            token=os.environ["AIGENCY_API_TOKEN"],
            assistant_id=int(os.environ["AIGENCY_ASSISTANT_ID"]),
        )

        evaluate_run(
            session_factory=SessionLocal,
            client=client,
            run_id=args.run_id,
        )

    with SessionLocal() as db:
        rows = get_run_results(db, args.run_id)
        summary = summarize_run(db, args.run_id)
        lower, upper = get_run_confidence_interval(db, args.run_id)

    print("Koşu ID:", args.run_id)
    print("Durum: completed")

    for row in rows:
        print(
            f"Soru {row['question_id']} | "
            f"Cevap: {row['response']!r} | "
            f"Doğru: {row['expected']} | "
            f"Puan: {row['accuracy']}"
        )

    print("Toplam:", summary["total"])
    print("Doğru:", summary["correct"])
    print("Yanlış:", summary["wrong"])
    print("Geçersiz:", summary["invalid"])
    print(f"Doğruluk: %{summary['accuracy'] * 100:.1f}")
    print(f"%95 metin gruplu bootstrap aralığı: %{lower * 100:.1f}–%{upper * 100:.1f}")
    print("Bu küçük koşu bağlantı denemesidir; genel başarı ölçümü değildir.")


if __name__ == "__main__":
    main()
