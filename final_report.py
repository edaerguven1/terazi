import json
from itertools import combinations
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from benchmark_snapshot import SNAPSHOT_FIELDS, content_hash, snapshot_questions
from comparison_service import compare_runs
from evaluation_report import (
    get_run_confidence_interval,
    get_run_resource_usage,
    summarize_run,
)
from models import Model, Question, Run

FINAL_PROTOCOL = {
    "parser_rule": "leading-choice-v2",
    "response_completion_rule": "accept-nonempty-length-v1",
    "question_count": 100,
}

FINAL_BENCHMARKS = (
    {
        "key": "belebele",
        "task_type": "reading",
        "title": "Belebele Türkçe",
        "subtitle": "Okuduğunu anlama · 100 soru",
    },
    {
        "key": "turkmorfbench",
        "task_type": "morphology",
        "title": "TurkMorfBench",
        "subtitle": "Türkçe biçim bilgisi · 100 soru",
    },
)

FINAL_PROVIDERS = ("evren", "aigency", "llama_cpp")
PROVIDER_LABELS = {
    "evren": "Gemma 4 31B",
    "aigency": "Alparslan",
    "llama_cpp": "Erk-14B Q4_K_M",
}
FINAL_MODEL_IDENTITIES = {
    "evren": {"model_identifier": "gemma-4-31b"},
    "aigency": {"assistant_id": 16},
    "llama_cpp": {"model_identifier": "erk-14b-q4_k_m"},
}


def is_final_candidate(run: Run) -> bool:
    settings = run.settings or {}
    return (
        run.status == "completed"
        and run.generation_method == "free-text-v1"
        and all(settings.get(name) == value for name, value in FINAL_PROTOCOL.items())
    )


def _is_final_model(model: Model) -> bool:
    expected = FINAL_MODEL_IDENTITIES.get(model.provider)
    return expected is not None and all(
        getattr(model, name) == value for name, value in expected.items()
    )


def _latest_runs_by_provider(
    db: Session,
    snapshot: dict,
) -> dict[str, tuple[Run, Model]]:
    rows = db.execute(
        select(Run, Model)
        .join(Model, Model.id == Run.model_id)
        .where(
            Run.status == "completed",
            Model.provider.in_(FINAL_PROVIDERS),
        )
        .order_by(Run.id.desc())
    ).all()

    by_benchmark: dict[int, dict[str, tuple[Run, Model]]] = {}
    for run, model in rows:
        selected = by_benchmark.setdefault(run.benchmark_id, {})
        if (
            model.provider not in selected
            and _is_final_model(model)
            and is_final_candidate(run)
            and all(
                run.settings.get(name) == snapshot[name] for name in SNAPSHOT_FIELDS
            )
        ):
            selected[model.provider] = (run, model)

    candidates = []
    for benchmark_id, selected in by_benchmark.items():
        if not selected:
            continue
        questions = db.scalars(
            select(Question)
            .where(Question.benchmark_id == benchmark_id)
            .order_by(Question.id)
        ).all()
        try:
            if snapshot_questions(questions) != snapshot:
                continue
        except (TypeError, ValueError):
            continue
        candidates.append(selected)

    # Ayrı set kayıtlarının koşuları karıştırılmaz. En çok sağlayıcısı olan
    # içerik eşleşmesi; eşitlikte en yeni uygun koşunun bulunduğu kayıt seçilir.
    return max(
        candidates,
        key=lambda group: (len(group), max(run.id for run, _ in group.values())),
        default={},
    )


def _load_final_snapshots(project_root: Path) -> dict[str, dict]:
    path = project_root / "config" / "butceli-olcum-kapsami.json"
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        fields = {
            key: value for key, value in manifest.items() if key != "manifest_sha256"
        }
        if manifest.get("manifest_sha256") != content_hash(fields):
            return {}
        snapshots = {}
        for entry in manifest["benchmarks"]:
            snapshot = entry["sample_snapshot"]
            task_type = entry["task_type"]
            if task_type in snapshots or set(snapshot) != set(SNAPSHOT_FIELDS):
                return {}
            if (
                type(snapshot["question_count"]) is not int
                or snapshot["question_count"] != 100
            ):
                return {}
            for name in ("source_sha256", "prompts_sha256"):
                value = snapshot[name]
                if (
                    not isinstance(value, str)
                    or len(value) != 64
                    or any(character not in "0123456789abcdef" for character in value)
                ):
                    return {}
            snapshots[task_type] = snapshot
        return snapshots if set(snapshots) == {"reading", "morphology"} else {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def _run_report(db: Session, run: Run, model: Model) -> dict[str, object]:
    result = summarize_run(db, run.id)
    return {
        "run_id": run.id,
        "model_id": model.id,
        "model_name": model.name,
        "provider": model.provider,
        "display_name": PROVIDER_LABELS.get(model.provider, model.name),
        **result,
        "confidence_interval": get_run_confidence_interval(db, run.id),
        "resources": get_run_resource_usage(db, run.id),
    }


def _comparison_report(
    db: Session,
    first: Run,
    second: Run,
) -> dict[str, object]:
    comparison = compare_runs(db, first.id, second.id)
    return {
        "first_run_id": first.id,
        "second_run_id": second.id,
        "accuracy_difference": comparison["accuracy_difference"],
        "difference_confidence_interval": comparison["difference_confidence_interval"],
        "difference_direction": comparison["difference_direction"],
    }


def _credit_report(
    project_root: Path,
    aigency_run_ids: list[int],
) -> dict[str, object] | None:
    path = project_root / "config" / "final-kredi-ozeti.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None

    observations = data.get("observations")
    if not isinstance(observations, list):
        return None
    records = {
        record.get("run_id"): record
        for record in observations
        if isinstance(record, dict)
    }
    if set(records) != set(aigency_run_ids):
        return None

    decreases = [records[run_id].get("observed_decrease") for run_id in aigency_run_ids]
    if any(type(value) is not int or value < 0 for value in decreases):
        return None
    final_record = records[aigency_run_ids[-1]]
    remaining = final_record.get("remaining_after_completion")
    if type(remaining) is not int or remaining < 0:
        return None

    return {
        "provider": data.get("provider", "AIGENCY"),
        "run_ids": aigency_run_ids,
        "observed_used": sum(decreases),
        "remaining_after_final": remaining,
        "note": data.get("note"),
    }


def build_final_report(db: Session, project_root: Path) -> dict[str, object]:
    groups = []
    final_run_ids = []
    aigency_run_ids = []
    snapshots = _load_final_snapshots(project_root)

    for benchmark in FINAL_BENCHMARKS:
        snapshot = snapshots.get(benchmark["task_type"])
        selected = (
            _latest_runs_by_provider(db, snapshot) if snapshot is not None else {}
        )
        benchmark_id = next((run.benchmark_id for run, _ in selected.values()), None)
        ordered = [
            selected[provider] for provider in FINAL_PROVIDERS if provider in selected
        ]
        reports = [_run_report(db, run, model) for run, model in ordered]
        reports.sort(key=lambda report: (-report["accuracy"], report["display_name"]))
        final_run_ids.extend(report["run_id"] for report in reports)
        aigency_run_ids.extend(
            report["run_id"] for report in reports if report["provider"] == "aigency"
        )

        comparisons = [
            _comparison_report(db, first[0], second[0])
            for first, second in combinations(ordered, 2)
        ]
        best_accuracy = max((report["accuracy"] for report in reports), default=None)

        groups.append(
            {
                **benchmark,
                "benchmark_id": benchmark_id,
                "complete": set(selected) == set(FINAL_PROVIDERS)
                and all(
                    report["total"] == FINAL_PROTOCOL["question_count"]
                    for report in reports
                ),
                "runs": reports,
                "winner_run_ids": [
                    report["run_id"]
                    for report in reports
                    if report["accuracy"] == best_accuracy
                ],
                "comparisons": comparisons,
            }
        )

    reports = [report for group in groups for report in group["runs"]]
    resources = [report["resources"] for report in reports]
    expected_answers = (
        len(FINAL_BENCHMARKS) * len(FINAL_PROVIDERS) * FINAL_PROTOCOL["question_count"]
    )

    return {
        "version": "final-report-v1",
        "protocol": "final-choice-v3",
        "complete": all(group["complete"] for group in groups),
        "totals": {
            "benchmarks": len(groups),
            "runs": len(final_run_ids),
            "answers": sum(report["total"] for report in reports),
        },
        "data_quality": {
            "expected_answers": expected_answers,
            "recorded_answers": sum(report["total"] for report in reports),
            "selection_extractable_answers": sum(
                report["total"] - report["invalid"] for report in reports
            ),
            "strict_format_valid_answers": sum(
                report["strict_format_valid"] for report in reports
            ),
            "truncated_answers": sum(
                resource["truncated_answers"] for resource in resources
            ),
            "latency_measured_answers": sum(
                resource["latency_measured_answers"] for resource in resources
            ),
            "token_reported_answers": sum(
                resource["token_reported_answers"] for resource in resources
            ),
            "finish_reason_recorded_answers": sum(
                resource["finish_reason_recorded_answers"] for resource in resources
            ),
        },
        "methodology": {
            "primary_metric": "Seçim doğruluğu",
            "generation_method": "free-text-v1",
            "parser_rule": FINAL_PROTOCOL["parser_rule"],
            "response_completion_rule": FINAL_PROTOCOL["response_completion_rule"],
            "bootstrap_repetitions": 2000,
            "bootstrap_seed": 42,
            "reading_group": "passage",
            "morphology_group": "stem",
        },
        "final_run_ids": final_run_ids,
        "groups": groups,
        "credit": _credit_report(project_root, aigency_run_ids),
        "notes": [
            *(
                ["Final örneklem manifesti bulunamadı veya geçersiz; set seçilmedi."]
                if not snapshots
                else []
            ),
            "Sonuçlar önceden sabitlenmiş 100 soruluk bütçeli altkümelere aittir.",
            "AIGENCY sıcaklık, çıktı token sınırı, token kullanımı ve bitiş nedeni bildirmez.",
            "Yerel Erk sonucu Q4_K_M nicemlemesi ve kayıtlı llama.cpp çalışma koşullarına aittir.",
        ],
    }
