import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Answer, Question, Run, Score
from scoring import bootstrap_grouped_accuracy_interval, summarize_results


def get_run_resource_usage(db: Session, run_id: int) -> dict:
    run = db.get(Run, run_id)
    if run is None:
        raise ValueError("Koşu bulunamadı.")

    answers = db.scalars(select(Answer).where(Answer.run_id == run_id)).all()
    latencies = [
        answer.latency_seconds
        for answer in answers
        if answer.latency_seconds is not None
        and math.isfinite(answer.latency_seconds)
        and answer.latency_seconds >= 0
    ]
    token_fields = ("prompt_tokens", "completion_tokens", "total_tokens")
    usages = [
        answer.usage
        for answer in answers
        if isinstance(answer.usage, dict)
        and all(
            type(answer.usage.get(name)) is int and answer.usage[name] >= 0
            for name in token_fields
        )
    ]
    duration = None
    if run.started_at is not None and run.finished_at is not None:
        duration = max(0.0, (run.finished_at - run.started_at).total_seconds())

    return {
        "run_id": run_id,
        "recorded_answers": len(answers),
        "latency_measured_answers": len(latencies),
        "token_reported_answers": len(usages),
        "run_duration_seconds": duration,
        "mean_latency_seconds": sum(latencies) / len(latencies) if latencies else None,
        **{
            name: sum(usage[name] for usage in usages)
            if usages and len(usages) == len(answers)
            else None
            for name in token_fields
        },
    }


def get_run_results(
    db: Session,
    run_id: int,
) -> list[dict[str, str | int | float | None]]:
    run = db.get(Run, run_id)

    if run is None:
        raise ValueError("Koşu bulunamadı.")

    if run.status != "completed":
        raise ValueError("Sonuç raporu için koşu tamamlanmış olmalı.")

    answers = db.execute(
        select(Answer, Question)
        .join(Question, Answer.question_id == Question.id)
        .where(Answer.run_id == run_id)
        .order_by(Question.id)
    ).all()

    scores = db.scalars(
        select(Score)
        .join(Answer, Score.answer_id == Answer.id)
        .where(Answer.run_id == run_id)
    ).all()

    metrics = {(score.answer_id, score.metric_name): score.value for score in scores}

    results = []

    for answer, question in answers:
        accuracy = metrics.get((answer.id, "accuracy"))
        format_valid = metrics.get((answer.id, "format_valid"))

        if accuracy is None or format_valid is None:
            raise ValueError("Cevabın puanları eksik.")

        results.append(
            {
                "question_id": question.id,
                "answer_id": answer.id,
                "source_id": question.source_id,
                "passage": question.passage,
                "response": answer.response_text,
                "expected": question.expected_answer,
                "accuracy": accuracy,
                "format_valid": format_valid,
            }
        )

    return results


def summarize_run(
    db: Session,
    run_id: int,
) -> dict[str, int | float]:
    rows = get_run_results(db, run_id)

    results = []

    for row in rows:
        accuracy = row["accuracy"]
        format_valid = row["format_valid"]

        if accuracy not in (0.0, 1.0) or format_valid not in (0.0, 1.0):
            raise ValueError("Kayıtlı puanlar 0 veya 1 olmalı.")

        if accuracy == 1.0 and format_valid == 0.0:
            raise ValueError("Geçersiz yanıt doğru olarak puanlanamaz.")

        results.append((int(accuracy), format_valid == 1.0))

    summary = summarize_results(results)
    summary["wrong"] = summary["total"] - summary["correct"] - summary["invalid"]

    return summary


def get_run_confidence_interval(
    db: Session,
    run_id: int,
) -> tuple[float, float]:
    rows = get_run_results(db, run_id)
    run = db.get(Run, run_id)

    if run is None or not isinstance(run.settings, dict):
        raise ValueError("Koşunun kayıtlı yöntem ayarları yok.")

    repetitions = run.settings.get("bootstrap_repetitions")
    seed = run.settings.get("bootstrap_seed")

    if any(
        not isinstance(value, int) or isinstance(value, bool)
        for value in (repetitions, seed)
    ):
        raise ValueError("Kayıtlı bootstrap ayarları geçersiz.")

    grouping = run.settings.get("bootstrap_grouping", "passage")

    if grouping not in ("passage", "stem"):
        raise ValueError("Desteklenmeyen bootstrap gruplaması.")

    stems = {}

    if grouping == "stem":
        questions = db.scalars(
            select(Question)
            .join(Answer, Answer.question_id == Question.id)
            .where(Answer.run_id == run_id)
        ).all()

        for question in questions:
            if question.task_type != "morphology" or not isinstance(
                question.source_data, dict
            ):
                raise ValueError("Gövde gruplaması için morfoloji kaydı gerekli.")

            stem = question.source_data.get("govde")

            if not isinstance(stem, str) or not stem.strip():
                raise ValueError("Gruplama için gövde gerekli.")

            stems[question.id] = stem

    groups: dict[str, list[int]] = {}

    for row in rows:
        accuracy = row["accuracy"]

        if accuracy not in (0.0, 1.0):
            raise ValueError("Doğruluk puanı 0 veya 1 olmalı.")

        if grouping == "passage":
            group_key = row["passage"]

            if not isinstance(group_key, str) or not group_key.strip():
                raise ValueError("Gruplama için okuma metni gerekli.")
        else:
            group_key = stems[row["question_id"]]

        groups.setdefault(group_key, []).append(int(accuracy))

    return bootstrap_grouped_accuracy_interval(
        groups=list(groups.values()),
        repetitions=repetitions,
        seed=seed,
    )
