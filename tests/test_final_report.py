from pathlib import Path

from final_report import FINAL_PROTOCOL, is_final_candidate
from models import Run


def test_final_report_endpoint_returns_stable_shape(client):
    response = client.get("/final-report")

    assert response.status_code == 200
    data = response.json()
    assert data["version"] == "final-report-v1"
    assert data["protocol"] == "final-choice-v3"
    assert [group["key"] for group in data["groups"]] == [
        "belebele",
        "turkmorfbench",
    ]
    assert set(data["totals"]) == {"benchmarks", "runs", "answers"}
    assert set(data["data_quality"]) == {
        "expected_answers",
        "recorded_answers",
        "selection_extractable_answers",
        "strict_format_valid_answers",
        "truncated_answers",
        "latency_measured_answers",
        "token_reported_answers",
        "finish_reason_recorded_answers",
    }
    assert data["methodology"]["bootstrap_repetitions"] == 2000


def test_final_candidate_requires_completed_shared_protocol():
    run = Run(
        model_id=1,
        benchmark_id=12,
        status="completed",
        settings={
            **FINAL_PROTOCOL,
            "generation_method": "free-text-v1",
        },
    )

    assert is_final_candidate(run)

    run.status = "failed"
    assert not is_final_candidate(run)

    run.status = "completed"
    run.settings = {**run.settings, "parser_rule": "single-letter-v1"}
    assert not is_final_candidate(run)


def test_credit_files_are_not_required_for_endpoint(client, monkeypatch):
    monkeypatch.setattr("main.BASE_DIR", Path("missing-project-root"))

    data = client.get("/final-report").json()

    assert data["credit"] is None
