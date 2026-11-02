from models import Benchmark, Model, Run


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
