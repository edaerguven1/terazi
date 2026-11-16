from datetime import UTC, datetime, timedelta

import pytest

from models import Answer, Benchmark, Model, Question, Run


@pytest.fixture
def resource_run(db_session):
    model = Model(name="Kaynak ölçümü")
    benchmark = Benchmark(name="Kaynak ölçümü seti")
    db_session.add_all([model, benchmark])
    db_session.flush()
    started = datetime(2026, 11, 5, tzinfo=UTC)
    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
        status="completed",
        started_at=started,
        finished_at=started + timedelta(seconds=12),
    )
    questions = [
        Question(benchmark_id=benchmark.id, question_text=text, expected_answer="A")
        for text in ["Birinci soru", "İkinci soru"]
    ]
    db_session.add_all([run, *questions])
    db_session.flush()
    answers = [
        Answer(run_id=run.id, question_id=question.id, response_text="A")
        for question in questions
    ]
    db_session.add_all(answers)
    db_session.flush()
    return run, answers


def test_resource_summary_returns_latency_and_token_totals(
    client, db_session, resource_run
):
    run, answers = resource_run
    for answer, seconds in zip(answers, [2.0, 4.0], strict=True):
        answer.latency_seconds = seconds
        answer.usage = {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}
        answer.finish_reason = "stop"
    db_session.flush()

    response = client.get(f"/runs/{run.id}/resources")

    assert response.status_code == 200
    assert response.json() == {
        "run_id": run.id,
        "recorded_answers": 2,
        "latency_measured_answers": 2,
        "token_reported_answers": 2,
        "finish_reason_recorded_answers": 2,
        "truncated_answers": 0,
        "truncated_rate": 0.0,
        "run_duration_seconds": 12.0,
        "mean_latency_seconds": 3.0,
        "prompt_tokens": 20,
        "completion_tokens": 4,
        "total_tokens": 24,
    }


def test_legacy_answers_do_not_show_zero_usage(client, resource_run):
    run, _ = resource_run
    data = client.get(f"/runs/{run.id}/resources").json()

    assert data["mean_latency_seconds"] is None
    assert data["total_tokens"] is None
    assert data["token_reported_answers"] == 0
    assert data["latency_measured_answers"] == 0
    assert data["finish_reason_recorded_answers"] == 0
    assert data["truncated_answers"] == 0
    assert data["truncated_rate"] == 0.0


def test_resource_summary_reports_length_limited_answers(
    client, db_session, resource_run
):
    run, answers = resource_run
    answers[0].finish_reason = "stop"
    answers[1].finish_reason = "length"
    db_session.flush()

    data = client.get(f"/runs/{run.id}/resources").json()

    assert data["finish_reason_recorded_answers"] == 2
    assert data["truncated_answers"] == 1
    assert data["truncated_rate"] == 0.5


@pytest.mark.parametrize(
    "missing_usage",
    [
        None,
        {},
        {"total_tokens": 10},
        {"prompt_tokens": True, "completion_tokens": 2, "total_tokens": 3},
    ],
)
def test_partial_usage_does_not_look_complete(
    client, db_session, resource_run, missing_usage
):
    run, answers = resource_run
    answers[0].latency_seconds = 4.0
    answers[0].usage = {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}
    answers[1].usage = missing_usage
    db_session.flush()

    data = client.get(f"/runs/{run.id}/resources").json()

    assert data["mean_latency_seconds"] == 4.0
    assert data["latency_measured_answers"] == 1
    assert data["token_reported_answers"] == 1
    assert data["total_tokens"] is None
    assert data["prompt_tokens"] is None
    assert data["completion_tokens"] is None


def test_reported_zero_tokens_are_preserved(client, db_session, resource_run):
    run, answers = resource_run
    for answer in answers:
        answer.usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    db_session.flush()

    data = client.get(f"/runs/{run.id}/resources").json()
    assert data["total_tokens"] == 0
    assert data["token_reported_answers"] == 2


def test_resource_summary_rejects_missing_run(client):
    assert client.get("/runs/2147483647/resources").status_code == 404
