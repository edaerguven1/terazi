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
    finish_reasons = [
        answer.finish_reason
        for answer in answers
        if answer.finish_reason in ("stop", "length")
    ]
    truncated_answers = finish_reasons.count("length")
    duration = None
    if run.started_at is not None and run.finished_at is not None:
        duration = max(0.0, (run.finished_at - run.started_at).total_seconds())

    return {
        "run_id": run_id,
        "recorded_answers": len(answers),
        "latency_measured_answers": len(latencies),
        "token_reported_answers": len(usages),
        "finish_reason_recorded_answers": len(finish_reasons),
        "truncated_answers": truncated_answers,
        "truncated_rate": truncated_answers / len(answers) if answers else 0.0,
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
    parser_rule = (run.settings or {}).get("parser_rule", "single-letter-v1")

    results = []

    for answer, question in answers:
        accuracy = metrics.get((answer.id, "accuracy"))
        format_valid = metrics.get((answer.id, "format_valid"))
        selection_extractable = metrics.get((answer.id, "selection_extractable"))

        if accuracy is None or format_valid is None:
            raise ValueError("Cevabın puanları eksik.")
        if parser_rule == "leading-choice-v2" and selection_extractable is None:
            raise ValueError("Cevabın seçim çıkarma puanı eksik.")
        if parser_rule == "single-letter-v1":
            selection_extractable = format_valid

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
                "selection_extractable": selection_extractable,
                "finish_reason": answer.finish_reason,
                "latency_seconds": answer.latency_seconds,
                "prompt_tokens": answer.usage.get("prompt_tokens")
                if isinstance(answer.usage, dict)
                else None,
                "completion_tokens": answer.usage.get("completion_tokens")
                if isinstance(answer.usage, dict)
                else None,
                "total_tokens": answer.usage.get("total_tokens")
                if isinstance(answer.usage, dict)
                else None,
            }
        )

    return results


def summarize_run(
    db: Session,
    run_id: int,
) -> dict[str, int | float]:
    rows = get_run_results(db, run_id)

    results = []
    strict_format_valid = 0

    for row in rows:
        accuracy = row["accuracy"]
        format_valid = row["format_valid"]
        selection_extractable = row["selection_extractable"]

        if any(
            value not in (0.0, 1.0)
            for value in (accuracy, format_valid, selection_extractable)
        ):
            raise ValueError("Kayıtlı puanlar 0 veya 1 olmalı.")

        if accuracy == 1.0 and selection_extractable == 0.0:
            raise ValueError("Geçersiz yanıt doğru olarak puanlanamaz.")

        results.append((int(accuracy), selection_extractable == 1.0))
        strict_format_valid += int(format_valid)

    summary = summarize_results(results)
    summary["wrong"] = summary["total"] - summary["correct"] - summary["invalid"]
    summary["strict_format_valid"] = strict_format_valid
    summary["strict_format_valid_rate"] = strict_format_valid / summary["total"]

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

    group_keys = get_result_group_keys(db, run, rows)
    groups: dict[str, list[int]] = {}

    for row in rows:
        accuracy = row["accuracy"]
        if accuracy not in (0.0, 1.0):
            raise ValueError("Doğruluk puanı 0 veya 1 olmalı.")
        groups.setdefault(group_keys[row["question_id"]], []).append(int(accuracy))

    return bootstrap_grouped_accuracy_interval(
        groups=list(groups.values()),
        repetitions=repetitions,
        seed=seed,
    )


def get_result_group_keys(db: Session, run: Run, rows: list[dict]) -> dict[int, str]:
    grouping = run.settings.get("bootstrap_grouping", "passage")

    if grouping not in ("passage", "stem"):
        raise ValueError("Desteklenmeyen bootstrap gruplaması.")

    stems = {}

    if grouping == "stem":
        questions = db.scalars(
            select(Question)
            .join(Answer, Answer.question_id == Question.id)
            .where(Answer.run_id == run.id)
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

    keys = {}

    for row in rows:
        if grouping == "passage":
            group_key = row["passage"]

            if not isinstance(group_key, str) or not group_key.strip():
                raise ValueError("Gruplama için okuma metni gerekli.")
        else:
            group_key = stems[row["question_id"]]

        keys[row["question_id"]] = group_key

    return keys
