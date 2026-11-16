from models import Benchmark, Model, Run


def test_create_model(client):
    response = client.post(
        "/models",
        json={
            "name": "Test modeli",
            "description": "Otomatik test kaydı",
        },
    )

    assert response.status_code == 201

    data = response.json()
    assert isinstance(data["id"], int)
    assert data["name"] == "Test modeli"
    assert data["description"] == "Otomatik test kaydı"


def test_get_model(client):
    created = client.post(
        "/models",
        json={"name": "Getirme testi modeli"},
    )
    assert created.status_code == 201
    model_id = created.json()["id"]

    response = client.get(f"/models/{model_id}")

    assert response.status_code == 200
    assert response.json()["id"] == model_id
    assert response.json()["name"] == "Getirme testi modeli"


def test_update_model_description(client):
    created = client.post(
        "/models",
        json={
            "name": "Güncelleme testi modeli",
            "description": "İlk açıklama",
        },
    )
    assert created.status_code == 201
    model_id = created.json()["id"]

    response = client.patch(
        f"/models/{model_id}",
        json={"description": "Yeni açıklama"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Güncelleme testi modeli"
    assert response.json()["description"] == "Yeni açıklama"

    fetched = client.get(f"/models/{model_id}")

    assert fetched.status_code == 200
    assert fetched.json()["description"] == "Yeni açıklama"


def test_delete_model(client):
    created = client.post(
        "/models",
        json={"name": "Silme testi modeli"},
    )
    assert created.status_code == 201
    model_id = created.json()["id"]

    deleted = client.delete(f"/models/{model_id}")

    assert deleted.status_code == 204
    assert deleted.content == b""

    fetched = client.get(f"/models/{model_id}")
    assert fetched.status_code == 404

    deleted_again = client.delete(f"/models/{model_id}")
    assert deleted_again.status_code == 404


def test_create_model_rejects_empty_name(client):
    response = client.post(
        "/models",
        json={"name": ""},
    )

    assert response.status_code == 422


def test_list_models_includes_created_model(client):
    created = client.post(
        "/models",
        json={"name": "Listeleme testi modeli"},
    )
    assert created.status_code == 201
    model_id = created.json()["id"]

    response = client.get("/models")

    assert response.status_code == 200

    records = response.json()
    assert isinstance(records, list)
    assert any(
        record["id"] == model_id and record["name"] == "Listeleme testi modeli"
        for record in records
    )


def test_update_missing_model_returns_404(client):
    created = client.post(
        "/models",
        json={"name": "Geçici model"},
    )
    assert created.status_code == 201
    model_id = created.json()["id"]

    deleted = client.delete(f"/models/{model_id}")
    assert deleted.status_code == 204

    response = client.patch(
        f"/models/{model_id}",
        json={"description": "Deneme"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Model bulunamadı"


def test_null_model_name_is_rejected_without_changing_record(client):
    created = client.post(
        "/models",
        json={"name": "Korunacak model"},
    )
    assert created.status_code == 201
    model_id = created.json()["id"]

    response = client.patch(
        f"/models/{model_id}",
        json={"name": None},
    )

    assert response.status_code == 422
    errors = response.json()["detail"]
    assert isinstance(errors, list)
    assert any(error["loc"] == ["body", "name"] for error in errors)

    fetched = client.get(f"/models/{model_id}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Korunacak model"


def test_delete_model_with_run_returns_409(client, db_session):
    created = client.post(
        "/models",
        json={"name": "Koşuda kullanılan model"},
    )
    assert created.status_code == 201
    model_id = created.json()["id"]

    benchmark = Benchmark(name="İlişki testi seti")
    db_session.add(benchmark)
    db_session.flush()

    run = Run(
        model_id=model_id,
        benchmark_id=benchmark.id,
    )
    db_session.add(run)
    db_session.commit()

    response = client.delete(f"/models/{model_id}")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Model ilişkili kayıtları bulunduğu için silinemez"
    )

    fetched = client.get(f"/models/{model_id}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == model_id


def test_create_model_saves_provider_and_assistant_id(client):
    response = client.post(
        "/models",
        json={
            "name": "Alparslan",
            "provider": "aigency",
            "assistant_id": 16,
        },
    )

    assert response.status_code == 201

    data = response.json()
    assert data["provider"] == "aigency"
    assert data["assistant_id"] == 16

    fetched = client.get(f"/models/{data['id']}")

    assert fetched.status_code == 200
    assert fetched.json()["provider"] == "aigency"
    assert fetched.json()["assistant_id"] == 16


def test_update_model_saves_provider_and_assistant_id(client):
    created = client.post(
        "/models",
        json={"name": "Bağlantısı hazırlanacak model"},
    )
    assert created.status_code == 201
    model_id = created.json()["id"]

    response = client.patch(
        f"/models/{model_id}",
        json={
            "provider": "aigency",
            "assistant_id": 16,
        },
    )

    assert response.status_code == 200
    assert response.json()["provider"] == "aigency"
    assert response.json()["assistant_id"] == 16
    assert response.json()["name"] == "Bağlantısı hazırlanacak model"

    fetched = client.get(f"/models/{model_id}")

    assert fetched.status_code == 200
    assert fetched.json()["provider"] == "aigency"
    assert fetched.json()["assistant_id"] == 16


def test_create_local_model_saves_identifier(client, db_session):
    response = client.post(
        "/models",
        json={
            "name": "Yerel Erk-14B Q4",
            "provider": "llama_cpp",
            "model_identifier": "erk-14b-q4_k_m",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data.get("model_identifier") == "erk-14b-q4_k_m"
    assert data["provider"] == "llama_cpp"
    assert data["assistant_id"] is None

    model = db_session.get(Model, data["id"])

    assert model.model_identifier == "erk-14b-q4_k_m"


def test_create_evren_model_saves_connection(client, db_session):
    response = client.post(
        "/models",
        json={
            "name": "Gemma 4 31B — EVREN",
            "provider": "evren",
            "model_identifier": "gemma-4-31b",
        },
    )

    assert response.status_code == 201, response.json()
    data = response.json()
    assert data["provider"] == "evren"
    assert data["model_identifier"] == "gemma-4-31b"
    assert data["assistant_id"] is None
    model = db_session.get(Model, data["id"])
    assert model.provider == "evren"
    assert model.model_identifier == "gemma-4-31b"
    fetched = client.get(f"/models/{model.id}")
    assert fetched.status_code == 200
    assert fetched.json() == data
