import pytest
from conftest import seed_question
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from evaluation_runner import evaluate_run
from models import Answer, Benchmark, Model, Question, QuestionExecution, Run, Score
from run_validation import DEFAULT_RUN_SETTINGS, bind_run_snapshot


@pytest.mark.parametrize(
    ("identifier", "method", "expected_status"),
    [
        ("gemma-4-31b", "free-text-v1", 201),
        ("gemma-4-31b", "grammar-choice-v1", 422),
        ("auto", "free-text-v1", 409),
    ],
)
def test_create_evren_run(client, db_session, identifier, method, expected_status):
    model = Model(name="EVREN API testi", provider="evren", model_identifier=identifier)
    benchmark = Benchmark(name="EVREN bağlantı testi")
    db_session.add_all([model, benchmark])
    db_session.flush()
    question = Question(
        benchmark_id=benchmark.id,
        question_text="Başkent neresidir?",
        expected_answer="B",
        passage="Ankara, Türkiye'nin başkentidir.",
        choices=["İstanbul", "Ankara", "İzmir", "Bursa"],
    )
    db_session.add(question)
    db_session.flush()

    response = client.post(
        "/runs",
        json={
            "model_id": model.id,
            "benchmark_id": benchmark.id,
            "generation_method": method,
        },
    )

    assert response.status_code == expected_status, response.json()
    if expected_status == 201:
        data = response.json()
        assert data["status"] == "pending"
        assert data["generation_method"] == "free-text-v1"
        run = db_session.get(Run, data["id"])
        assert run.settings["provider"] == "evren"
        assert run.settings["model_identifier"] == identifier
        assert run.settings["thinking"] is False
        assert len(run.settings["source_sha256"]) == 64
        assert len(run.settings["prompts_sha256"]) == 64
        assert run.settings["question_count"] == 1
        enqueued = client.post(f"/runs/{run.id}/enqueue")
        assert enqueued.status_code == 202, enqueued.json()
        assert enqueued.json()["status"] == "queued"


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
    assert data["generation_method"] == "free-text-v1"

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

    question = Question(
        benchmark_id=benchmark.id,
        passage="Ankara, Türkiye'nin başkentidir.",
        question_text="Türkiye'nin başkenti neresidir?",
        choices=["İstanbul", "Ankara", "İzmir", "Bursa"],
        expected_answer="B",
    )
    db_session.add(question)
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
        "generation_method": "free-text-v1",
        "started_at": None,
        "finished_at": None,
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


def test_retry_failed_run_without_blocked_questions(client, db_session):
    model = Model(
        name="Yeniden deneme testi modeli",
        provider="aigency",
        assistant_id=16,
    )
    benchmark = Benchmark(name="Yeniden deneme testi seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
        status="failed",
    )
    db_session.add(run)
    db_session.flush()

    question = Question(
        benchmark_id=benchmark.id,
        passage="Ankara, Türkiye'nin başkentidir.",
        question_text="Türkiye'nin başkenti neresidir?",
        choices=["İstanbul", "Ankara", "İzmir", "Bursa"],
        expected_answer="B",
    )
    db_session.add(question)
    db_session.flush()

    run_id = run.id

    response = client.post(f"/runs/{run_id}/retry")

    assert response.status_code == 202, response.json()
    assert response.json()["id"] == run_id
    assert response.json()["status"] == "queued"

    db_session.refresh(run)
    assert run.status == "queued"


@pytest.mark.parametrize("execution_status", ["processing", "uncertain"])
def test_retry_rejects_blocked_question(
    client,
    db_session,
    execution_status,
):
    model = Model(name="Engellenen yeniden deneme modeli")
    benchmark = Benchmark(name="Engellenen yeniden deneme seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    question = Question(
        benchmark_id=benchmark.id,
        question_text="Deneme sorusu?",
        expected_answer="B",
    )
    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
        status="failed",
    )

    db_session.add_all([question, run])
    db_session.flush()

    execution = QuestionExecution(
        run_id=run.id,
        question_id=question.id,
        status=execution_status,
    )
    db_session.add(execution)
    db_session.flush()

    response = client.post(f"/runs/{run.id}/retry")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Koşuda incelenmesi gereken soru işlemleri var."
    )

    db_session.refresh(run)
    db_session.refresh(execution)

    assert run.status == "failed"
    assert execution.status == execution_status


def test_retry_rejects_running_run(client, db_session):
    model = Model(name="Çalışan koşu testi modeli")
    benchmark = Benchmark(name="Çalışan koşu testi seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
        status="running",
    )
    db_session.add(run)
    db_session.flush()

    response = client.post(f"/runs/{run.id}/retry")

    assert response.status_code == 409

    db_session.refresh(run)
    assert run.status == "running"


def test_retry_reuses_saved_answer(client, db_session):
    factory = sessionmaker(
        bind=db_session.bind,
        join_transaction_mode="create_savepoint",
    )

    _, _, run_id, question_id = seed_question(factory)

    with factory.begin() as db:
        run = db.get(Run, run_id)
        run.status = "failed"
        run.settings = dict(DEFAULT_RUN_SETTINGS)
        question = db.get(Question, question_id)
        question.passage = "Ankara, Türkiye'nin başkentidir."
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"
        bind_run_snapshot(db, run)

        answer = Answer(
            run_id=run_id,
            question_id=question_id,
            response_text="B",
        )
        db.add(answer)
        db.flush()
        answer_id = answer.id

    response = client.post(f"/runs/{run_id}/retry")

    assert response.status_code == 202

    class UnexpectedClient:
        assistant_id = 16

        def ask(self, prompt):
            pytest.fail("Kayıtlı cevap yeniden modele sorulmamalı.")

    answer_ids = evaluate_run(
        session_factory=factory,
        client=UnexpectedClient(),
    )

    assert answer_ids == [answer_id]

    with factory() as db:
        assert db.get(Run, run_id).status == "completed"

        scores = db.scalars(select(Score).where(Score.answer_id == answer_id)).all()

        assert {score.metric_name: score.value for score in scores} == {
            "accuracy": 1.0,
            "format_valid": 1.0,
            "selection_extractable": 1.0,
        }


@pytest.mark.parametrize(
    ("provider", "assistant_id", "expected_detail"),
    [
        ("aigency", 16, "Kıyaslama setinde soru yok."),
        (None, None, "Modelin sağlayıcısı desteklenmiyor."),
        ("aigency", None, "Modelin AIGENCY bağlantı bilgileri geçersiz."),
    ],
)
def test_enqueue_rejects_invalid_configuration(
    client,
    db_session,
    provider,
    assistant_id,
    expected_detail,
):
    model = Model(
        name="Geçersiz yapılandırma testi",
        provider=provider,
        assistant_id=assistant_id,
    )
    benchmark = Benchmark(name="Boş test seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
    )
    db_session.add(run)
    db_session.flush()

    response = client.post(f"/runs/{run.id}/enqueue")

    assert response.status_code == 409
    assert response.json()["detail"] == expected_detail

    db_session.refresh(run)
    assert run.status == "pending"


def test_retry_rejects_empty_benchmark(client, db_session):
    model = Model(
        name="Boş set retry testi modeli",
        provider="aigency",
        assistant_id=16,
    )
    benchmark = Benchmark(name="Boş retry seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
        status="failed",
    )
    db_session.add(run)
    db_session.flush()

    response = client.post(f"/runs/{run.id}/retry")

    assert response.status_code == 409
    assert response.json()["detail"] == "Kıyaslama setinde soru yok."

    db_session.refresh(run)
    assert run.status == "failed"


def test_list_runs_includes_created_run(client, db_session):
    model = Model(name="Liste testi modeli")
    benchmark = Benchmark(name="Liste testi seti")

    db_session.add_all([model, benchmark])
    db_session.flush()

    run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
    )
    db_session.add(run)
    db_session.flush()

    response = client.get("/runs")

    assert response.status_code == 200
    assert {
        "id": run.id,
        "model_id": model.id,
        "benchmark_id": benchmark.id,
        "status": "pending",
        "generation_method": "free-text-v1",
        "started_at": None,
        "finished_at": None,
    } in response.json()


def test_list_runs_orders_newest_first(client, db_session):
    model = Model(name="Sıralama testi modeli")
    benchmark = Benchmark(name="Sıralama testi seti")
    db_session.add_all([model, benchmark])
    db_session.flush()

    older_run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
    )
    db_session.add(older_run)
    db_session.flush()

    newer_run = Run(
        model_id=model.id,
        benchmark_id=benchmark.id,
    )
    db_session.add(newer_run)
    db_session.flush()

    response = client.get("/runs")

    assert response.status_code == 200

    run_ids = [item["id"] for item in response.json()]

    assert run_ids.index(newer_run.id) < run_ids.index(older_run.id)


def test_run_results_rejects_unfinished_run(client, db_session):
    factory = sessionmaker(
        bind=db_session.bind,
        join_transaction_mode="create_savepoint",
    )
    _, _, run_id, _ = seed_question(factory)

    response = client.get(f"/runs/{run_id}/results")

    assert response.status_code == 409
    assert response.json() == {"detail": "Sonuç raporu için koşu tamamlanmış olmalı."}


def test_run_results_returns_summary(client, db_session):
    factory = sessionmaker(
        bind=db_session.bind,
        join_transaction_mode="create_savepoint",
    )
    _, _, run_id, question_id = seed_question(factory)

    run = db_session.get(Run, run_id)
    run.status = "completed"
    run.settings = dict(DEFAULT_RUN_SETTINGS)

    question = db_session.get(Question, question_id)
    question.passage = "Ankara, Türkiye'nin başkentidir."
    question.expected_answer = "B"

    answer = Answer(
        run_id=run_id,
        question_id=question_id,
        response_text="B",
    )
    db_session.add(answer)
    db_session.flush()

    db_session.add_all(
        [
            Score(
                answer_id=answer.id,
                metric_name="accuracy",
                value=1.0,
            ),
            Score(
                answer_id=answer.id,
                metric_name="format_valid",
                value=1.0,
            ),
            Score(
                answer_id=answer.id,
                metric_name="selection_extractable",
                value=1.0,
            ),
        ]
    )
    db_session.flush()

    second_question = Question(
        benchmark_id=run.benchmark_id,
        question_text="Fransa'nın başkenti neresidir?",
        passage="Paris, Fransa'nın başkentidir.",
        expected_answer="A",
    )
    db_session.add(second_question)
    db_session.flush()

    second_answer = Answer(
        run_id=run_id,
        question_id=second_question.id,
        response_text="A",
    )
    db_session.add(second_answer)
    db_session.flush()

    db_session.add_all(
        [
            Score(
                answer_id=second_answer.id,
                metric_name="accuracy",
                value=1.0,
            ),
            Score(
                answer_id=second_answer.id,
                metric_name="format_valid",
                value=1.0,
            ),
            Score(
                answer_id=second_answer.id,
                metric_name="selection_extractable",
                value=1.0,
            ),
        ]
    )
    db_session.flush()

    response = client.get(f"/runs/{run_id}/results")

    assert response.status_code == 200, response.json()
    assert response.json() == {
        "run_id": run_id,
        "total": 2,
        "correct": 2,
        "wrong": 0,
        "invalid": 0,
        "accuracy": 1.0,
        "invalid_rate": 0.0,
        "strict_format_valid": 2,
        "strict_format_valid_rate": 1.0,
        "confidence_interval": [1.0, 1.0],
        "confidence_interval_note": None,
    }


def test_run_results_without_settings_returns_summary(client, db_session):
    factory = sessionmaker(
        bind=db_session.bind,
        join_transaction_mode="create_savepoint",
    )
    _, _, run_id, question_id = seed_question(factory)

    run = db_session.get(Run, run_id)
    run.status = "completed"
    run.settings = None

    answer = Answer(
        run_id=run_id,
        question_id=question_id,
        response_text="Ankara",
    )
    db_session.add(answer)
    db_session.flush()

    db_session.add_all(
        [
            Score(
                answer_id=answer.id,
                metric_name="accuracy",
                value=1.0,
            ),
            Score(
                answer_id=answer.id,
                metric_name="format_valid",
                value=1.0,
            ),
        ]
    )
    db_session.flush()

    response = client.get(f"/runs/{run_id}/results")

    assert response.status_code == 200, response.json()
    assert response.json() == {
        "run_id": run_id,
        "total": 1,
        "correct": 1,
        "wrong": 0,
        "invalid": 0,
        "accuracy": 1.0,
        "invalid_rate": 0.0,
        "strict_format_valid": 1,
        "strict_format_valid_rate": 1.0,
        "confidence_interval": None,
        "confidence_interval_note": (
            "Koşunun yöntem ayarları kayıtlı olmadığı için güven aralığı hesaplanmadı."
        ),
    }
