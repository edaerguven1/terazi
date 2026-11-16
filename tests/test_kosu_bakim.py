import json

import pytest

from experiments import kosu_bakim
from models import QuestionExecution, Run


def test_mark_run_failed_preserves_backup(
    session_factory,
    question_ids,
    monkeypatch,
    tmp_path,
):
    _, _, run_id, _ = question_ids
    monkeypatch.setattr(kosu_bakim, "BACKUP_DIR", tmp_path)

    with session_factory.begin() as db:
        db.get(Run, run_id).status = "running"

    with session_factory.begin() as db:
        backup_path = kosu_bakim.mark_run_failed(
            db,
            run_id,
            reason="Worker'ın kapandığı doğrulandı.",
            worker_stopped=True,
        )

    backup = json.loads(backup_path.read_text(encoding="utf-8"))

    assert backup["run"]["id"] == run_id
    assert backup["run"]["status"] == "running"
    assert backup["reason"] == "Worker'ın kapandığı doğrulandı."

    with session_factory() as db:
        run = db.get(Run, run_id)

        assert run.status == "failed"
        assert run.finished_at is None


def test_backup_failure_leaves_run_unchanged(
    session_factory,
    question_ids,
    monkeypatch,
):
    _, _, run_id, _ = question_ids

    with session_factory.begin() as db:
        db.get(Run, run_id).status = "running"

    def failed_backup(run, execution, reason):
        raise OSError("Yedek yazılamadı.")

    monkeypatch.setattr(kosu_bakim, "save_backup", failed_backup)

    with (
        pytest.raises(OSError, match="Yedek yazılamadı"),
        session_factory.begin() as db,
    ):
        kosu_bakim.mark_run_failed(
            db,
            run_id,
            reason="Worker'ın kapandığı doğrulandı.",
            worker_stopped=True,
        )

    with session_factory() as db:
        run = db.get(Run, run_id)

        assert run.status == "running"
        assert run.error_message is None


def test_release_execution_preserves_backup(
    session_factory,
    question_ids,
    monkeypatch,
    tmp_path,
):
    _, _, run_id, question_id = question_ids
    monkeypatch.setattr(kosu_bakim, "BACKUP_DIR", tmp_path)

    with session_factory.begin() as db:
        db.get(Run, run_id).status = "failed"

        execution = QuestionExecution(
            run_id=run_id,
            question_id=question_id,
            status="uncertain",
        )
        db.add(execution)
        db.flush()
        execution_id = execution.id

    reason = "Sağlayıcı kontrolü sonrası yeniden deneme kararı verildi."

    with session_factory.begin() as db:
        backup_path = kosu_bakim.release_execution(
            db=db,
            run_id=run_id,
            execution_id=execution_id,
            reason=reason,
            worker_stopped=True,
            resend_approved=True,
        )

    backup = json.loads(backup_path.read_text(encoding="utf-8"))

    assert backup["run"]["id"] == run_id
    assert backup["execution"]["id"] == execution_id
    assert backup["execution"]["status"] == "uncertain"
    assert backup["reason"] == reason

    with session_factory() as db:
        assert db.get(QuestionExecution, execution_id) is None
        assert db.get(Run, run_id).status == "failed"


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("completed", "Yalnızca belirsiz"),
        ("other_run", "Bu koşuya ait"),
    ],
)
def test_release_rejects_wrong_execution(
    session_factory,
    question_ids,
    monkeypatch,
    tmp_path,
    case,
    message,
):
    model_id, benchmark_id, run_id, question_id = question_ids
    monkeypatch.setattr(kosu_bakim, "BACKUP_DIR", tmp_path)

    with session_factory.begin() as db:
        db.get(Run, run_id).status = "failed"
        owner_run_id = run_id

        if case == "other_run":
            other_run = Run(
                model_id=model_id,
                benchmark_id=benchmark_id,
                status="failed",
            )
            db.add(other_run)
            db.flush()
            owner_run_id = other_run.id

        execution = QuestionExecution(
            run_id=owner_run_id,
            question_id=question_id,
            status="completed" if case == "completed" else "uncertain",
        )
        db.add(execution)
        db.flush()
        execution_id = execution.id

    with (
        pytest.raises(ValueError, match=message),
        session_factory.begin() as db,
    ):
        kosu_bakim.release_execution(
            db,
            run_id,
            execution_id,
            reason="Test incelemesi.",
            worker_stopped=True,
            resend_approved=True,
        )

    with session_factory() as db:
        assert db.get(QuestionExecution, execution_id) is not None

    assert list(tmp_path.iterdir()) == []
