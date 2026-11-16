import pytest

import comparison_service
from comparison_service import compare_runs, get_paired_run_difference
from models import Answer, Question, Run, Score
from run_validation import MORPHOLOGY_RUN_SETTINGS


def test_pairing_uses_question_ids_and_recorded_bootstrap_settings(monkeypatch):
    settings = {"bootstrap_repetitions": 300, "bootstrap_seed": 7}
    first = Run(id=1, settings=dict(settings))
    second = Run(id=2, settings=dict(settings))
    rows = {
        1: [
            {"question_id": 10, "passage": "Metin A", "accuracy": 0},
            {"question_id": 20, "passage": "Metin A", "accuracy": 1},
            {"question_id": 30, "passage": "Metin B", "accuracy": 0},
        ],
        2: [
            {"question_id": 30, "passage": "Metin B", "accuracy": 1},
            {"question_id": 10, "passage": "Metin A", "accuracy": 1},
            {"question_id": 20, "passage": "Metin A", "accuracy": 0},
        ],
    }
    monkeypatch.setattr(
        comparison_service, "get_run_results", lambda db, run_id: rows[run_id]
    )
    received = {}

    def fake_interval(groups, repetitions, seed):
        received.update(groups=groups, repetitions=repetitions, seed=seed)
        return -0.5, 1.0

    monkeypatch.setattr(
        comparison_service,
        "bootstrap_grouped_accuracy_difference_interval",
        fake_interval,
    )

    data = get_paired_run_difference(None, first, second)

    assert received == {
        "groups": [[(0, 1), (1, 0)], [(0, 1)]],
        "repetitions": 300,
        "seed": 7,
    }
    assert data["accuracy_difference"] == pytest.approx(1 / 3)
    assert data["difference_confidence_interval"] == (-0.5, 1.0)
    assert data["paired_group_count"] == 2


def test_paired_morphology_groups_same_stem_and_keeps_invalid_answers(
    session_factory, question_ids
):
    model_id, benchmark_id, first_id, question_id = question_ids
    with session_factory.begin() as db:
        first = db.get(Run, first_id)
        first.status = "completed"
        first.settings = dict(MORPHOLOGY_RUN_SETTINGS)
        second = Run(
            model_id=model_id,
            benchmark_id=benchmark_id,
            status="completed",
            settings=dict(MORPHOLOGY_RUN_SETTINGS),
        )
        db.add(second)
        db.flush()
        second_id = second.id
        questions = [db.get(Question, question_id)]
        for _ in range(2):
            question = Question(
                benchmark_id=benchmark_id, question_text="Görev", expected_answer="B"
            )
            db.add(question)
            questions.append(question)
        for question, stem in zip(questions, ["Kırık", "Kırık", "Ankara"], strict=True):
            question.task_type = "morphology"
            question.passage = None
            question.source_data = {"govde": stem}
        db.flush()

        for run, scores in [(first, [0, 0, 0]), (second, [1, 1, 0])]:
            for index, question in enumerate(questions):
                invalid = run is second and index == 2
                answer = Answer(
                    run_id=run.id,
                    question_id=question.id,
                    response_text="Geçersiz yanıt"
                    if invalid
                    else "B"
                    if scores[index]
                    else "C",
                )
                db.add(answer)
                db.flush()
                db.add_all(
                    [
                        Score(
                            answer_id=answer.id,
                            metric_name="accuracy",
                            value=scores[index],
                        ),
                        Score(
                            answer_id=answer.id,
                            metric_name="format_valid",
                            value=0 if invalid else 1,
                        ),
                        Score(
                            answer_id=answer.id,
                            metric_name="selection_extractable",
                            value=0 if invalid else 1,
                        ),
                    ]
                )

    with session_factory() as db:
        data = compare_runs(db, first_id, second_id)

    assert data["accuracy_difference"] == pytest.approx(2 / 3)
    assert data["difference_confidence_interval"] == (0.0, 1.0)
    assert data["paired_group_count"] == 2
    assert data["second"]["invalid"] == 1


def test_pairing_rejects_missing_question(monkeypatch):
    monkeypatch.setattr(
        comparison_service,
        "get_run_results",
        lambda db, run_id: [{"question_id": run_id, "accuracy": 1}],
    )
    with pytest.raises(ValueError, match="aynı sorular"):
        get_paired_run_difference(None, Run(id=1), Run(id=2))
