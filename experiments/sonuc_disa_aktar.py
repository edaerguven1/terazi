import argparse
import csv
from pathlib import Path

from database import SessionLocal
from evaluation_report import get_run_results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", type=int, required=True)
    args = parser.parse_args()

    with SessionLocal() as db:
        rows = get_run_results(db, args.run_id)

    output_dir = Path(__file__).resolve().parent.parent / "results"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"run_{args.run_id}.csv"

    fields = [
        "run_id",
        "question_id",
        "answer_id",
        "source_id",
        "response",
        "expected",
        "accuracy",
        "format_valid",
    ]

    with output_path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()

        for row in rows:
            writer.writerow(
                {
                    "run_id": args.run_id,
                    **{field: row[field] for field in fields if field != "run_id"},
                }
            )

    print("Dışa aktarılan cevap sayısı:", len(rows))
    print("Dosya:", output_path)


if __name__ == "__main__":
    main()
