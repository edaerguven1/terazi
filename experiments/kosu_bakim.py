import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from database import SessionLocal
from logging_config import configure_logging
from models import QuestionExecution, Run

BACKUP_DIR = Path(__file__).resolve().parent.parent / "maintenance_backups"


def save_backup(
    run: Run,
    execution: QuestionExecution | None,
    reason: str,
) -> Path:
    def record_values(record):
        if record is None:
            return None

        return {
            column.key: getattr(record, column.key)
            for column in inspect(type(record)).column_attrs
        }

    snapshot = {
        "saved_at": datetime.now(UTC).isoformat(),
        "reason": reason,
        "run": record_values(run),
        "execution": record_values(execution),
    }

    folder = BACKUP_DIR
    folder.mkdir(parents=True, exist_ok=True)

    path = folder / f"run_{run.id}_{uuid4().hex}.json"
    path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    return path


def mark_run_failed(
    db: Session,
    run_id: int,
    reason: str,
    worker_stopped: bool,
) -> Path:
    if not worker_stopped:
        raise ValueError("Önce worker'ın durduğu doğrulanmalı.")

    if not reason or not reason.strip():
        raise ValueError("İşlem gerekçesi gerekli.")

    run = db.get(
        Run,
        run_id,
        with_for_update=True,
        populate_existing=True,
    )

    if run is None:
        raise ValueError("Koşu bulunamadı.")

    if run.status != "running":
        raise ValueError("Yalnızca running koşu elle başarısız işaretlenebilir.")

    backup_path = save_backup(run, None, reason.strip())

    run.status = "failed"
    run.error_message = f"Manuel kurtarma: {reason.strip()}"

    return backup_path


def release_execution(
    db: Session,
    run_id: int,
    execution_id: int,
    reason: str,
    worker_stopped: bool,
    resend_approved: bool,
) -> Path:
    if not worker_stopped:
        raise ValueError("Önce worker'ın durduğu doğrulanmalı.")

    if not resend_approved:
        raise ValueError("İnceleme sonrası yeniden gönderim açıkça onaylanmalı.")

    if not reason or not reason.strip():
        raise ValueError("İşlem gerekçesi gerekli.")

    run = db.get(
        Run,
        run_id,
        with_for_update=True,
        populate_existing=True,
    )

    if run is None:
        raise ValueError("Koşu bulunamadı.")

    if run.status != "failed":
        raise ValueError("Önce koşu failed durumuna alınmalı.")

    execution = db.get(
        QuestionExecution,
        execution_id,
        with_for_update=True,
        populate_existing=True,
    )

    if execution is None or execution.run_id != run.id:
        raise ValueError("Bu koşuya ait soru işlemi bulunamadı.")

    if execution.status not in ("processing", "uncertain"):
        raise ValueError("Yalnızca belirsiz veya yarım kalmış işlem kaldırılabilir.")

    backup_path = save_backup(run, execution, reason.strip())

    db.delete(execution)
    run.error_message = (
        f"Manuel inceleme: işlem {execution_id} kaldırıldı. Gerekçe: {reason.strip()}"
    )

    return backup_path


def main() -> None:
    configure_logging()

    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", type=int, required=True)

    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--mark-failed", action="store_true")
    actions.add_argument("--release-execution", type=int)

    parser.add_argument("--reason", default="")
    parser.add_argument("--worker-stopped", action="store_true")
    parser.add_argument("--approve-resend", action="store_true")

    args = parser.parse_args()

    if args.mark_failed:
        with SessionLocal.begin() as db:
            backup_path = mark_run_failed(
                db=db,
                run_id=args.run_id,
                reason=args.reason,
                worker_stopped=args.worker_stopped,
            )

        print("Koşu elle failed olarak işaretlendi.")
        print("İşlem öncesi yedek:", backup_path)
        return
    if args.release_execution is not None:
        with SessionLocal.begin() as db:
            backup_path = release_execution(
                db=db,
                run_id=args.run_id,
                execution_id=args.release_execution,
                reason=args.reason,
                worker_stopped=args.worker_stopped,
                resend_approved=args.approve_resend,
            )

        print("Seçilen soru işlemi kaldırıldı.")
        print("Koşu failed durumunda; otomatik başlatılmadı.")
        print("İşlem öncesi yedek:", backup_path)
        return

    with SessionLocal() as db:
        run = db.get(Run, args.run_id)

        if run is None:
            raise SystemExit("Koşu bulunamadı.")

        print("Koşu ID:", run.id)
        print("Durum:", run.status)
        print("Hata açıklaması:", run.error_message)

        executions = db.scalars(
            select(QuestionExecution)
            .where(
                QuestionExecution.run_id == run.id,
                QuestionExecution.status.in_(["processing", "uncertain"]),
            )
            .order_by(QuestionExecution.id)
        ).all()

        print("İncelenecek işlem sayısı:", len(executions))

        for execution in executions:
            print(
                f"İşlem ID: {execution.id} | "
                f"Soru ID: {execution.question_id} | "
                f"Durum: {execution.status}"
            )


if __name__ == "__main__":
    main()
