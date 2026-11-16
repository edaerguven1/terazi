import argparse
import csv
import json
from pathlib import Path

from database import SessionLocal
from evaluation_report import (
    get_run_confidence_interval,
    get_run_resource_usage,
    get_run_results,
    summarize_run,
)
from models import Run


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", type=int, required=True)
    args = parser.parse_args()

    with SessionLocal() as db:
        rows = get_run_results(db, args.run_id)
        run = db.get(Run, args.run_id)
        summary = summarize_run(db, args.run_id)
        summary["confidence_interval"] = get_run_confidence_interval(db, args.run_id)
        resources = get_run_resource_usage(db, args.run_id)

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
        "selection_extractable",
        "finish_reason",
        "latency_seconds",
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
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

    summary_path = output_path.with_name(f"run_{args.run_id}_summary.json")
    summary_path.write_text(
        json.dumps(
            {
                "run_id": run.id,
                "model_id": run.model_id,
                "benchmark_id": run.benchmark_id,
                "status": run.status,
                "settings": run.settings,
                "started_at": run.started_at.isoformat()
                if run.started_at is not None
                else None,
                "finished_at": run.finished_at.isoformat()
                if run.finished_at is not None
                else None,
                "results": summary,
                "resources": resources,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print("Özet:", summary_path)


if __name__ == "__main__":
    main()
