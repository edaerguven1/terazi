import pytest

import evaluation_report
from evaluation_report import (
    get_run_confidence_interval,
    get_run_results,
    summarize_run,
)
from models import Answer, Question, Run, Score
from run_validation import DEFAULT_RUN_SETTINGS, MORPHOLOGY_RUN_SETTINGS


def test_report_matches_answers_with_scores(session_factory, question_ids):
    _, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        question.expected_answer = "B"
        question.source_id = "deneme:0"

        run = db.get(Run, run_id)
        run.status = "completed"

        answer = Answer(
            run_id=run_id,
            question_id=question_id,
            response_text="C",
        )
        db.add(answer)
        db.flush()
        answer_id = answer.id

        db.add_all(
            [
                Score(
                    answer_id=answer_id,
                    metric_name="accuracy",
                    value=0.0,
                ),
                Score(
                    answer_id=answer_id,
                    metric_name="format_valid",
                    value=1.0,
                ),
            ]
        )

    with session_factory() as db:
        results = get_run_results(db, run_id)

    assert results == [
        {
            "question_id": question_id,
            "answer_id": answer_id,
            "source_id": "deneme:0",
            "passage": None,
            "response": "C",
            "expected": "B",
            "accuracy": 0.0,
            "format_valid": 1.0,
            "selection_extractable": 1.0,
            "finish_reason": None,
            "latency_seconds": None,
            "prompt_tokens": None,
            "completion_tokens": None,
            "total_tokens": None,
        }
    ]


def test_report_rejects_unfinished_run(session_factory, question_ids):
    _, _, run_id, _ = question_ids

    with (
        session_factory() as db,
        pytest.raises(ValueError, match="tamamlanmış olmalı"),
    ):
        get_run_results(db, run_id)


def test_run_summary_counts_each_result_type(session_factory, question_ids):
    _, benchmark_id, run_id, first_question_id = question_ids

    with session_factory.begin() as db:
        run = db.get(Run, run_id)
        run.status = "completed"

        first = db.get(Question, first_question_id)
        first.expected_answer = "B"

        second = Question(
            benchmark_id=benchmark_id,
            question_text="İkinci soru?",
            expected_answer="B",
        )
        third = Question(
            benchmark_id=benchmark_id,
            question_text="Üçüncü soru?",
            expected_answer="B",
        )
        db.add_all([second, third])
        db.flush()

        examples = [
            (first.id, "B", 1.0, 1.0),
            (second.id, "C", 0.0, 1.0),
            (third.id, "A veya B", 0.0, 0.0),
        ]

        for question_id, response, accuracy, format_valid in examples:
            answer = Answer(
                run_id=run_id,
                question_id=question_id,
                response_text=response,
            )
            db.add(answer)
            db.flush()

            db.add_all(
                [
                    Score(
                        answer_id=answer.id,
                        metric_name="accuracy",
                        value=accuracy,
                    ),
                    Score(
                        answer_id=answer.id,
                        metric_name="format_valid",
                        value=format_valid,
                    ),
                ]
            )

    with session_factory() as db:
        summary = summarize_run(db, run_id)

    assert summary["total"] == 3
    assert summary["correct"] == 1
    assert summary["wrong"] == 1
    assert summary["invalid"] == 1
    assert summary["accuracy"] == pytest.approx(1 / 3)
    assert summary["invalid_rate"] == pytest.approx(1 / 3)
    assert summary["strict_format_valid"] == 2
    assert summary["strict_format_valid_rate"] == pytest.approx(2 / 3)


def test_confidence_interval_groups_questions_by_passage(
    session_factory,
    question_ids,
):
    _, benchmark_id, run_id, first_question_id = question_ids

    examples = [
        ("Birinci okuma metni.", 1.0),
        ("Birinci okuma metni.", 0.0),
        ("İkinci okuma metni.", 1.0),
        ("İkinci okuma metni.", 0.0),
    ]

    with session_factory.begin() as db:
        run = db.get(Run, run_id)
        run.status = "completed"
        run.settings = dict(DEFAULT_RUN_SETTINGS)
        for index, (passage, accuracy) in enumerate(examples):
            if index == 0:
                question = db.get(Question, first_question_id)
            else:
                question = Question(
                    benchmark_id=benchmark_id,
                    question_text=f"Deneme sorusu {index}?",
                    expected_answer="B",
                )
                db.add(question)

            question.passage = passage
            question.expected_answer = "B"
            db.flush()

            answer = Answer(
                run_id=run_id,
                question_id=question.id,
                response_text="B" if accuracy == 1.0 else "C",
            )
            db.add(answer)
            db.flush()

            db.add_all(
                [
                    Score(
                        answer_id=answer.id,
                        metric_name="accuracy",
                        value=accuracy,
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

    with session_factory() as db:
        lower, upper = get_run_confidence_interval(db, run_id)

    assert lower == 0.5
    assert upper == 0.5


def test_confidence_interval_uses_saved_settings(monkeypatch):
    run = Run(
        settings={
            "bootstrap_repetitions": 300,
            "bootstrap_seed": 7,
        }
    )

    class FakeDB:
        def get(self, model, run_id):
            assert model is Run
            assert run_id == 123
            return run

    def fake_results(db, run_id):
        return [
            {"question_id": 1, "passage": "Birinci metin", "accuracy": 1.0},
            {"question_id": 2, "passage": "İkinci metin", "accuracy": 0.0},
        ]

    received = {}

    def fake_bootstrap(groups, repetitions, seed):
        received.update(
            groups=groups,
            repetitions=repetitions,
            seed=seed,
        )
        return 0.1, 0.9

    monkeypatch.setattr(
        evaluation_report,
        "get_run_results",
        fake_results,
    )
    monkeypatch.setattr(
        evaluation_report,
        "bootstrap_grouped_accuracy_interval",
        fake_bootstrap,
    )

    result = get_run_confidence_interval(FakeDB(), 123)

    assert received == {
        "groups": [[1], [0]],
        "repetitions": 300,
        "seed": 7,
    }
    assert result == (0.1, 0.9)


def test_confidence_interval_groups_morphology_by_stem(
    session_factory,
    question_ids,
):
    _, benchmark_id, run_id, first_question_id = question_ids
    examples = [
        ("Kırık", 1.0),
        ("Kırık", 0.0),
        ("Ankara", 1.0),
    ]

    with session_factory.begin() as db:
        run = db.get(Run, run_id)
        run.status = "completed"
        run.settings = dict(MORPHOLOGY_RUN_SETTINGS)

        for index, (stem, accuracy) in enumerate(examples):
            if index == 0:
                question = db.get(Question, first_question_id)
            else:
                question = Question(
                    benchmark_id=benchmark_id,
                    question_text=f"Deneme sorusu {index}",
                    expected_answer="B",
                )
                db.add(question)

            question.task_type = "morphology"
            question.passage = None
            question.source_data = {"govde": stem}
            db.flush()

            answer = Answer(
                run_id=run_id,
                question_id=question.id,
                response_text="B" if accuracy == 1.0 else "C",
            )
            db.add(answer)
            db.flush()

            db.add_all(
                [
                    Score(
                        answer_id=answer.id,
                        metric_name="accuracy",
                        value=accuracy,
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

    with session_factory() as db:
        interval = get_run_confidence_interval(db, run_id)

    assert interval == (0.5, 1.0)
