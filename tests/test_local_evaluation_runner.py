from sqlalchemy import select

from evaluation_runner import evaluate_run, select_queued_run
from local_model_client import LocalModelClient
from models import Benchmark, Model, Question, Run, Score


def test_local_run_completes_and_scores(
    session_factory,
    question_ids,
    monkeypatch,
):
    model_id, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        model = db.get(Model, model_id)
        model.provider = "llama_cpp"
        model.assistant_id = None
        model.model_identifier = "erk-14b-q4_k_m"

        question = db.get(Question, question_id)
        question.passage = "Ankara, Türkiye'nin başkentidir."
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"

    client = LocalModelClient(
        base_url="http://127.0.0.1:8081",
        model_identifier="erk-14b-q4_k_m",
    )

    def fake_ask(question):
        return {"message": "B"}

    monkeypatch.setattr(client, "ask", fake_ask)

    answer_ids = evaluate_run(
        session_factory=session_factory,
        client=client,
        run_id=run_id,
    )

    assert len(answer_ids) == 1

    with session_factory() as db:
        run = db.get(Run, run_id)

        assert run.status == "completed"
        assert run.started_at is not None
        assert run.finished_at is not None
        assert run.settings["temperature"] == 0
        assert run.settings["max_tokens"] == 128

        scores = db.scalars(select(Score).where(Score.answer_id == answer_ids[0])).all()

        assert {score.metric_name: score.value for score in scores} == {
            "accuracy": 1.0,
            "format_valid": 1.0,
        }


def test_queue_selects_only_matching_local_model(session_factory):
    with session_factory.begin() as db:
        benchmark = Benchmark(name="Yerel kuyruk testi")

        remote_model = Model(
            name="AIGENCY modeli",
            provider="aigency",
            assistant_id=16,
        )
        other_local_model = Model(
            name="Başka yerel model",
            provider="llama_cpp",
            model_identifier="baska-model",
        )
        target_model = Model(
            name="Yerel Erk",
            provider="llama_cpp",
            model_identifier="erk-14b-q4_k_m",
        )

        db.add_all([benchmark, remote_model, other_local_model, target_model])
        db.flush()

        runs = [
            Run(
                model_id=model.id,
                benchmark_id=benchmark.id,
                status="queued",
            )
            for model in [remote_model, other_local_model, target_model]
        ]
        db.add_all(runs)
        db.flush()

        selected = select_queued_run(
            db,
            model_identifier="erk-14b-q4_k_m",
        )

        assert selected is not None
        assert selected.id == runs[2].id
        assert runs[0].status == "queued"
        assert runs[1].status == "queued"
