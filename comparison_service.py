from sqlalchemy import select
from sqlalchemy.orm import Session

from benchmark_snapshot import SNAPSHOT_FIELDS
from evaluation_report import (
    get_result_group_keys,
    get_run_confidence_interval,
    get_run_results,
    summarize_run,
)
from models import Answer, Run
from scoring import bootstrap_grouped_accuracy_difference_interval

MODEL_SETTING_FIELDS = frozenset(
    {
        "provider",
        "model_identifier",
        "model_repository",
        "model_revision",
        "model_file",
        "model_sha256",
        "quantization",
        "runtime_version",
        "context_size",
        "gpu_layers",
        "chat_template_file",
        "chat_template_source_revision",
        "chat_template_sha256",
    }
)
GENERATION_SETTING_LABELS = {
    "temperature": "Sıcaklık",
    "max_tokens": "Çıktı token sınırı",
    "thinking": "Düşünme modu",
}


def method_settings(run: Run) -> dict:
    settings = {
        key: value
        for key, value in (run.settings or {}).items()
        if key not in MODEL_SETTING_FIELDS and key not in GENERATION_SETTING_LABELS
    }
    settings.setdefault("generation_method", "free-text-v1")
    settings.setdefault("bootstrap_grouping", "passage")
    return settings


def comparison_notes(first: Run, second: Run) -> list[str]:
    notes = []
    if not any(name in first.settings for name in SNAPSHOT_FIELDS):
        notes.append(
            "Eski koşularda kaynak/istem hash'i kayıtlı değil; geçmiş veri ve "
            "istemlerin aynı olduğu doğrulanamıyor."
        )
    for key, label in GENERATION_SETTING_LABELS.items():
        if first.settings.get(key) is None or second.settings.get(key) is None:
            notes.append(
                f"{label} en az bir koşuda kayıtlı değil; bu ayarın eşitliği doğrulanamıyor."
            )
    if any(
        first.settings.get(key) != second.settings.get(key)
        for key in MODEL_SETTING_FIELDS
    ):
        notes.append(
            "Sağlayıcı, model veya çalıştırma bilgileri farklı; sonuçlar bu "
            "dağıtım koşullarıyla birlikte yorumlanmalıdır."
        )
    return notes


def validate_comparison(first: Run, second: Run) -> None:
    if first.status != "completed" or second.status != "completed":
        raise ValueError("Karşılaştırma için iki koşu da tamamlanmış olmalı.")

    if first.benchmark_id != second.benchmark_id:
        raise ValueError("Karşılaştırılacak koşular aynı kıyaslama setini kullanmalı.")
    if not first.settings or not second.settings:
        raise ValueError(
            "Karşılaştırma için iki koşunun da yöntem ayarları kayıtlı olmalı."
        )
    required = (
        "prompt_version",
        "parser_rule",
        "bootstrap_repetitions",
        "bootstrap_seed",
    )
    if any(name not in run.settings for run in (first, second) for name in required):
        raise ValueError(
            "Karşılaştırma için iki koşunun da yöntem ayarları kayıtlı olmalı."
        )

    if any(
        name in run.settings for run in (first, second) for name in SNAPSHOT_FIELDS
    ) and any(
        name not in run.settings for run in (first, second) for name in SNAPSHOT_FIELDS
    ):
        raise ValueError("Karşılaştırma için kaynak ve istem hash bilgileri eksik.")

    if method_settings(first) != method_settings(second):
        raise ValueError("Karşılaştırılacak koşuların yöntem ayarları eşleşmeli.")

    for name in GENERATION_SETTING_LABELS:
        first_value = first.settings.get(name)
        second_value = second.settings.get(name)
        if (
            first_value is not None
            and second_value is not None
            and first_value != second_value
        ):
            raise ValueError(
                f"Karşılaştırılacak koşuların üretim ayarı eşleşmeli: {name}."
            )


def validate_answered_questions(
    db: Session,
    first: Run,
    second: Run,
) -> None:
    first_question_ids = set(
        db.scalars(select(Answer.question_id).where(Answer.run_id == first.id)).all()
    )
    second_question_ids = set(
        db.scalars(select(Answer.question_id).where(Answer.run_id == second.id)).all()
    )

    if not first_question_ids or first_question_ids != second_question_ids:
        raise ValueError("Koşuların cevaplanan soru kapsamı eşleşmeli ve boş olmamalı.")


def get_comparable_runs(
    db: Session,
    first_run_id: int,
    second_run_id: int,
) -> tuple[Run, Run]:
    if first_run_id == second_run_id:
        raise ValueError("Karşılaştırma için iki farklı koşu seçilmeli.")

    first = db.get(Run, first_run_id)
    second = db.get(Run, second_run_id)

    if first is None or second is None:
        raise ValueError("Karşılaştırılacak koşulardan biri bulunamadı.")

    validate_comparison(first, second)
    validate_answered_questions(db, first, second)

    return first, second


def compare_runs(
    db: Session,
    first_run_id: int,
    second_run_id: int,
) -> dict[str, object]:
    first, second = get_comparable_runs(
        db,
        first_run_id,
        second_run_id,
    )

    reports = []

    for run in (first, second):
        reports.append(
            {
                "run_id": run.id,
                "model_id": run.model_id,
                "model_settings": {
                    key: value
                    for key, value in run.settings.items()
                    if key in MODEL_SETTING_FIELDS
                },
                **summarize_run(db, run.id),
                "confidence_interval": get_run_confidence_interval(db, run.id),
            }
        )

    difference = get_paired_run_difference(db, first, second)

    return {
        "first": reports[0],
        "second": reports[1],
        "settings": method_settings(first)
        | {
            name: first.settings[name]
            for name in GENERATION_SETTING_LABELS
            if first.settings.get(name) is not None
            and first.settings.get(name) == second.settings.get(name)
        },
        "comparison_notes": comparison_notes(first, second),
        **difference,
    }


def get_paired_run_difference(db: Session, first: Run, second: Run) -> dict:
    first_rows = get_run_results(db, first.id)
    second_rows = get_run_results(db, second.id)
    second_by_id = {row["question_id"]: row for row in second_rows}
    if not first_rows or {row["question_id"] for row in first_rows} != set(
        second_by_id
    ):
        raise ValueError(
            "Eşli hesap için aynı soruların iki koşuda da bulunması gerekli."
        )

    group_keys = get_result_group_keys(db, first, first_rows)
    if group_keys != get_result_group_keys(db, second, second_rows):
        raise ValueError("Eşli hesap için soru grupları eşleşmeli.")

    groups: dict[str, list[tuple[int, int]]] = {}
    for row in first_rows:
        other = second_by_id[row["question_id"]]
        if any(
            score not in (0.0, 1.0) for score in (row["accuracy"], other["accuracy"])
        ):
            raise ValueError("Doğruluk puanı 0 veya 1 olmalı.")
        pair = (int(row["accuracy"]), int(other["accuracy"]))
        groups.setdefault(group_keys[row["question_id"]], []).append(pair)

    interval = bootstrap_grouped_accuracy_difference_interval(
        list(groups.values()),
        repetitions=first.settings.get("bootstrap_repetitions"),
        seed=first.settings.get("bootstrap_seed"),
    )
    difference = sum(
        second_score - first_score
        for group in groups.values()
        for first_score, second_score in group
    ) / len(first_rows)
    return {
        "accuracy_difference": difference,
        "difference_confidence_interval": interval,
        "paired_group_count": len(groups),
        "difference_direction": "second_minus_first",
        "difference_method": "paired-grouped-bootstrap-v1",
    }
