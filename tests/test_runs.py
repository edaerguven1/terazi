import pytest

from models import Answer, Benchmark, Model, Question, Run


def test_create_run(client, db_session):
    model = Model(
        name="Koşu testi modeli",
        provider="aigency",
        assistant_id=16,
    )
    benchmark = Benchmark(name="Koşu testi seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    model_id = model.id
    benchmark_id = benchmark.id

    response = client.post(
        "/runs",
        json={
            "model_id": model_id,
            "benchmark_id": benchmark_id,
        },
    )

    assert response.status_code == 201, response.json()

    data = response.json()

    assert data["model_id"] == model_id
    assert data["benchmark_id"] == benchmark_id
    assert data["status"] == "pending"

    saved = db_session.get(Run, data["id"])

    assert saved is not None
    assert saved.model_id == model_id
    assert saved.benchmark_id == benchmark_id
    assert saved.status == "pending"


def test_create_run_rejects_missing_model(client, db_session):
    benchmark = Benchmark(name="Eksik model testi")
    db_session.add(benchmark)
    db_session.flush()

    response = client.post(
        "/runs",
        json={
            "model_id": 2_000_000_000,
            "benchmark_id": benchmark.id,
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Model bulunamadı."


def test_create_run_rejects_missing_benchmark(client, db_session):
    model = Model(
        name="Eksik set testi modeli",
        provider="aigency",
        assistant_id=16,
    )
    db_session.add(model)
    db_session.flush()

    response = client.post(
        "/runs",
        json={
            "model_id": model.id,
            "benchmark_id": 2_000_000_000,
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Kıyaslama seti bulunamadı."


def test_enqueue_pending_run(client, db_session):
    model = Model(
        name="Kuyruk testi modeli",
        provider="aigency",
        assistant_id=16,
    )
    benchmark = Benchmark(name="Kuyruk testi seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
    )
    db_session.add(run)
    db_session.flush()

    run_id = run.id
    assert run.status == "pending"

    response = client.post(f"/runs/{run_id}/enqueue")

    assert response.status_code == 202, response.json()
    assert response.json()["id"] == run_id
    assert response.json()["status"] == "queued"

    db_session.expire_all()
    saved = db_session.get(Run, run_id)

    assert saved.status == "queued"


def test_enqueue_rejects_already_queued_run(client, db_session):
    model = Model(name="Tekrar kuyruk testi modeli")
    benchmark = Benchmark(name="Tekrar kuyruk testi seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
        status="queued",
    )
    db_session.add(run)
    db_session.flush()

    response = client.post(f"/runs/{run.id}/enqueue")

    assert response.status_code == 409
    assert response.json()["detail"] == ("Yalnızca bekleyen koşu kuyruğa alınabilir.")

    db_session.refresh(run)
    assert run.status == "queued"


@pytest.mark.parametrize(
    "status",
    ["pending", "queued", "running", "completed", "failed"],
)
def test_get_run_returns_current_status(client, db_session, status):
    model = Model(name="Durum testi modeli")
    benchmark = Benchmark(name="Durum testi seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
        status=status,
    )
    db_session.add(run)
    db_session.flush()

    response = client.get(f"/runs/{run.id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": run.id,
        "model_id": model.id,
        "benchmark_id": benchmark.id,
        "status": status,
    }


def test_progress_counts_saved_answers(client, db_session):
    model = Model(name="İlerleme testi modeli")
    benchmark = Benchmark(name="İlerleme testi seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    first = Question(
        benchmark_id=benchmark.id,
        question_text="Birinci soru?",
        expected_answer="B",
    )
    second = Question(
        benchmark_id=benchmark.id,
        question_text="İkinci soru?",
        expected_answer="A",
    )
    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
        status="running",
    )

    db_session.add_all([first, second, run])
    db_session.flush()

    answer = Answer(
        run_id=run.id,
        question_id=first.id,
        response_text="C",
    )
    db_session.add(answer)
    db_session.flush()

    response = client.get(f"/runs/{run.id}/progress")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == run.id
    assert data["status"] == "running"
    assert data["total_questions"] == 2
    assert data["answered_questions"] == 1
