"""Depodaki altı final koşusunu veritabanına yükler; model çağrısı yapmaz.

Kaynak setler ve 100+100 altküme de eksikse yüklenir. Kayıtlı ham cevaplar
yeniden puanlanır; sonuç yayımlanan CSV ve özetle eşleşmezse hiçbir koşu eklenmez.
"""

import csv
import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from benchmark_snapshot import SNAPSHOT_FIELDS, snapshot_questions
from database import SessionLocal
from evaluation_report import summarize_run
from experiments import belebele_yukle, turkmorfbench_cekirdek_yukle
from experiments.butceli_olcum_yukle import import_budget_manifest
from final_report import FINAL_MODEL_IDENTITIES, PROVIDER_LABELS
from models import Answer, Model, Question, Run
from scoring_service import score_saved_answer

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FINAL_RUNS = (
    (18, "evren", "reading"),
    (19, "llama_cpp", "reading"),
    (20, "aigency", "reading"),
    (21, "evren", "morphology"),
    (22, "llama_cpp", "morphology"),
    (23, "aigency", "morphology"),
)
TOKEN_FIELDS = ("prompt_tokens", "completion_tokens", "total_tokens")
VERIFIED_RESULTS = ("total", "correct", "wrong", "invalid", "strict_format_valid")


def read_recorded_run(results_dir: Path, run_id: int) -> tuple[dict, list[dict]]:
    summary = json.loads(
        (results_dir / f"run_{run_id}_summary.json").read_text(encoding="utf-8")
    )
    with (results_dir / f"run_{run_id}.csv").open(
        encoding="utf-8-sig", newline=""
    ) as file:
        return summary, list(csv.DictReader(file))


def get_or_create_model(db: Session, provider: str) -> Model:
    identity = FINAL_MODEL_IDENTITIES[provider]
    model = db.scalar(
        select(Model)
        .filter_by(provider=provider, **identity)
        .order_by(Model.id)
        .limit(1)
    )
    if model is None:
        model = Model(name=PROVIDER_LABELS[provider], provider=provider, **identity)
        db.add(model)
        db.flush()
    return model


def import_recorded_run(
    db: Session,
    benchmark_id: int,
    provider: str,
    summary: dict,
    rows: list[dict],
) -> tuple[int, bool]:
    """Koşuyu ekler. (koşu kimliği, eklendi mi) döndürür; commit çağırana aittir."""
    model = get_or_create_model(db, provider)
    started_at = datetime.fromisoformat(summary["started_at"])
    # Aynı model, set ve başlangıç zamanı aynı koşu demektir; tekrar eklenmez.
    existing_id = db.scalar(
        select(Run.id)
        .where(
            Run.model_id == model.id,
            Run.benchmark_id == benchmark_id,
            Run.started_at == started_at,
        )
        .limit(1)
    )
    if existing_id is not None:
        return existing_id, False

    questions = list(
        db.scalars(
            select(Question)
            .where(Question.benchmark_id == benchmark_id)
            .order_by(Question.id)
        )
    )
    settings = summary["settings"]
    if snapshot_questions(questions) != {
        name: settings.get(name) for name in SNAPSHOT_FIELDS
    }:
        raise ValueError("Soru seti, kayıtlı koşunun içerik özetiyle eşleşmiyor.")

    by_source_id = {question.source_id: question for question in questions}
    if len(rows) != len(questions) or {row["source_id"] for row in rows} != set(
        by_source_id
    ):
        raise ValueError("Kayıtlı cevaplar soru setini tam olarak kapsamıyor.")

    run = Run(
        model_id=model.id,
        benchmark_id=benchmark_id,
        status="completed",
        settings=settings,
        started_at=started_at,
        finished_at=datetime.fromisoformat(summary["finished_at"]),
    )
    db.add(run)
    db.flush()

    for row in rows:
        answer = Answer(
            run_id=run.id,
            question_id=by_source_id[row["source_id"]].id,
            response_text=row["response"],
            finish_reason=row["finish_reason"] or None,
            latency_seconds=float(row["latency_seconds"])
            if row["latency_seconds"]
            else None,
            usage={name: int(row[name]) for name in TOKEN_FIELDS}
            if all(row[name] for name in TOKEN_FIELDS)
            else None,
        )
        db.add(answer)
        db.flush()
        score, _ = score_saved_answer(db, answer.id)
        if score != float(row["accuracy"]):
            raise ValueError(
                f"Yeniden hesaplanan puan kayıtla eşleşmiyor: {row['source_id']}"
            )

    recomputed = summarize_run(db, run.id)
    if any(recomputed[name] != summary["results"][name] for name in VERIFIED_RESULTS):
        raise ValueError("Yeniden hesaplanan özet, yayımlanan sonuçla eşleşmiyor.")

    return run.id, True


def main() -> None:
    belebele_yukle.main()
    turkmorfbench_cekirdek_yukle.main()

    manifest, parent = (
        json.loads((PROJECT_ROOT / "config" / name).read_text(encoding="utf-8"))
        for name in ("butceli-olcum-kapsami.json", "olcum-kapsami.json")
    )
    with SessionLocal.begin() as db:
        benchmark_ids = {
            task_type: benchmark_id
            for benchmark_id, task_type, _, _ in import_budget_manifest(
                db, manifest, parent
            )
        }
        for recorded_id, provider, task_type in FINAL_RUNS:
            summary, rows = read_recorded_run(PROJECT_ROOT / "results", recorded_id)
            run_id, inserted = import_recorded_run(
                db, benchmark_ids[task_type], provider, summary, rows
            )
            print(
                f"Kayıtlı koşu {recorded_id} -> Koşu {run_id}: "
                f"{'eklendi' if inserted else 'zaten var'} "
                f"({summary['results']['correct']}/{summary['results']['total']})"
            )

    print("Demo verisi hazır. Model çağrısı yapılmadı.")


if __name__ == "__main__":
    main()
