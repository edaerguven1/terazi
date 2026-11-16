from models import Question


def test_create_benchmark(client):
    response = client.post(
        "/benchmarks",
        json={
            "name": "Test kıyaslama seti",
            "description": "Otomatik test kaydı",
        },
    )

    assert response.status_code == 201

    data = response.json()
    assert isinstance(data["id"], int)
    assert data["name"] == "Test kıyaslama seti"
    assert data["description"] == "Otomatik test kaydı"


def test_get_benchmark(client):
    created = client.post(
        "/benchmarks",
        json={"name": "Getirme testi seti"},
    )
    assert created.status_code == 201
    benchmark_id = created.json()["id"]

    response = client.get(f"/benchmarks/{benchmark_id}")

    assert response.status_code == 200
    assert response.json()["id"] == benchmark_id
    assert response.json()["name"] == "Getirme testi seti"


def test_update_benchmark_description(client):
    created = client.post(
        "/benchmarks",
        json={
            "name": "Güncelleme testi seti",
            "description": "İlk açıklama",
        },
    )
    assert created.status_code == 201
    benchmark_id = created.json()["id"]

    response = client.patch(
        f"/benchmarks/{benchmark_id}",
        json={"description": "Yeni açıklama"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Güncelleme testi seti"
    assert response.json()["description"] == "Yeni açıklama"

    fetched = client.get(f"/benchmarks/{benchmark_id}")

    assert fetched.status_code == 200
    assert fetched.json()["description"] == "Yeni açıklama"


def test_delete_benchmark(client):
    created = client.post(
        "/benchmarks",
        json={"name": "Silme testi seti"},
    )
    assert created.status_code == 201
    benchmark_id = created.json()["id"]

    deleted = client.delete(f"/benchmarks/{benchmark_id}")

    assert deleted.status_code == 204
    assert deleted.content == b""

    fetched = client.get(f"/benchmarks/{benchmark_id}")
    assert fetched.status_code == 404

    deleted_again = client.delete(f"/benchmarks/{benchmark_id}")
    assert deleted_again.status_code == 404


def test_create_benchmark_rejects_empty_name(client):
    response = client.post(
        "/benchmarks",
        json={"name": ""},
    )

    assert response.status_code == 422


def test_list_benchmarks_includes_created_benchmark(client):
    created = client.post(
        "/benchmarks",
        json={"name": "Listeleme testi seti"},
    )
    assert created.status_code == 201
    benchmark_id = created.json()["id"]

    response = client.get("/benchmarks")

    assert response.status_code == 200

    records = response.json()
    assert isinstance(records, list)
    assert any(
        record["id"] == benchmark_id and record["name"] == "Listeleme testi seti"
        for record in records
    )


def test_update_missing_benchmark_returns_404(client):
    created = client.post(
        "/benchmarks",
        json={"name": "Geçici set"},
    )
    assert created.status_code == 201
    benchmark_id = created.json()["id"]

    deleted = client.delete(f"/benchmarks/{benchmark_id}")
    assert deleted.status_code == 204

    response = client.patch(
        f"/benchmarks/{benchmark_id}",
        json={"description": "Deneme"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Kıyaslama seti bulunamadı"


def test_null_benchmark_name_is_rejected_without_changing_record(client):
    created = client.post(
        "/benchmarks",
        json={"name": "Korunacak set"},
    )
    assert created.status_code == 201
    benchmark_id = created.json()["id"]

    response = client.patch(
        f"/benchmarks/{benchmark_id}",
        json={"name": None},
    )

    assert response.status_code == 422
    errors = response.json()["detail"]
    assert isinstance(errors, list)
    assert any(error["loc"] == ["body", "name"] for error in errors)

    fetched = client.get(f"/benchmarks/{benchmark_id}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Korunacak set"


def test_delete_benchmark_with_question_returns_409(client, db_session):
    created = client.post(
        "/benchmarks",
        json={"name": "Sorusu bulunan set"},
    )
    assert created.status_code == 201
    benchmark_id = created.json()["id"]

    question = Question(
        benchmark_id=benchmark_id,
        question_text="Türkiye'nin başkenti neresidir?",
        expected_answer="Ankara",
    )
    db_session.add(question)
    db_session.commit()

    response = client.delete(f"/benchmarks/{benchmark_id}")

    assert response.status_code == 409

    fetched = client.get(f"/benchmarks/{benchmark_id}")
    assert fetched.status_code == 200
