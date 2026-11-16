import pytest
from conftest import seed_question
from sqlalchemy.orm import sessionmaker

from comparison_service import (
    compare_runs,
    get_comparable_runs,
    validate_answered_questions,
    validate_comparison,
)
from models import Answer, Benchmark, Question, Run, Score
from run_validation import DEFAULT_RUN_SETTINGS


def test_comparison_rejects_different_benchmarks():
    first = Run(
        id=1,
        model_id=1,
        benchmark_id=7,
        status="completed",
    )
    second = Run(
        id=2,
        model_id=2,
        benchmark_id=9,
        status="completed",
    )

    with pytest.raises(ValueError, match="aynı kıyaslama setini"):
        validate_comparison(first, second)


@pytest.mark.parametrize(
    ("first_status", "second_status"),
    [
        ("running", "completed"),
        ("completed", "running"),
    ],
)
def test_comparison_rejects_unfinished_runs(first_status, second_status):
    first = Run(
        id=1,
        model_id=1,
        benchmark_id=9,
        status=first_status,
    )
    second = Run(
        id=2,
        model_id=2,
        benchmark_id=9,
        status=second_status,
    )

    with pytest.raises(ValueError, match="iki koşu da tamamlanmış"):
        validate_comparison(first, second)


@pytest.mark.parametrize(
    ("first_settings", "second_settings"),
    [
        (None, DEFAULT_RUN_SETTINGS),
        (DEFAULT_RUN_SETTINGS, None),
        ({}, DEFAULT_RUN_SETTINGS),
        (DEFAULT_RUN_SETTINGS, {}),
    ],
)
def test_comparison_rejects_missing_settings(
    first_settings,
    second_settings,
):
    first = Run(
        id=1,
        model_id=1,
        benchmark_id=9,
        status="completed",
        settings=first_settings,
    )
    second = Run(
        id=2,
        model_id=2,
        benchmark_id=9,
        status="completed",
        settings=second_settings,
    )

    with pytest.raises(ValueError, match="yöntem ayarları kayıtlı"):
        validate_comparison(first, second)


def test_comparison_rejects_different_settings():
    first_settings = dict(DEFAULT_RUN_SETTINGS)
    second_settings = dict(DEFAULT_RUN_SETTINGS)
    second_settings["prompt_version"] = "reading-v2"

    first = Run(
        id=1,
        model_id=1,
        benchmark_id=9,
        status="completed",
        settings=first_settings,
    )
    second = Run(
        id=2,
        model_id=2,
        benchmark_id=9,
        status="completed",
        settings=second_settings,
    )

    with pytest.raises(ValueError, match="yöntem ayarları eşleşmeli"):
        validate_comparison(first, second)


def test_comparison_accepts_matching_runs():
    first = Run(
        id=1,
        model_id=1,
        benchmark_id=9,
        status="completed",
        settings=dict(DEFAULT_RUN_SETTINGS),
    )
    second = Run(
        id=2,
        model_id=2,
        benchmark_id=9,
        status="completed",
        settings=dict(DEFAULT_RUN_SETTINGS),
    )

    assert validate_comparison(first, second) is None


def test_comparison_rejects_different_answered_questions(
    session_factory,
    question_ids,
):
    model_id, benchmark_id, first_run_id, first_question_id = question_ids

    with session_factory.begin() as db:
        first = db.get(Run, first_run_id)

        second = Run(
            model_id=model_id,
            benchmark_id=benchmark_id,
        )
        other_question = Question(
            benchmark_id=benchmark_id,
            question_text="Fransa'nın başkenti neresidir?",
            expected_answer="Paris",
        )
        db.add_all([second, other_question])
        db.flush()

        db.add_all(
            [
                Answer(
                    run_id=first.id,
                    question_id=first_question_id,
                    response_text="Ankara",
                ),
                Answer(
                    run_id=second.id,
                    question_id=other_question.id,
                    response_text="Paris",
                ),
            ]
        )
        db.flush()

        with pytest.raises(ValueError, match="soru kapsamı eşleşmeli"):
            validate_answered_questions(db, first, second)


def test_comparison_accepts_same_answered_questions(
    session_factory,
    question_ids,
):
    model_id, benchmark_id, first_run_id, question_id = question_ids

    with session_factory.begin() as db:
        first = db.get(Run, first_run_id)
        second = Run(
            model_id=model_id,
            benchmark_id=benchmark_id,
        )
        db.add(second)
        db.flush()

        db.add_all(
            [
                Answer(
                    run_id=first.id,
                    question_id=question_id,
                    response_text="Ankara",
                ),
                Answer(
                    run_id=second.id,
                    question_id=question_id,
                    response_text="İstanbul",
                ),
            ]
        )
        db.flush()

        assert validate_answered_questions(db, first, second) is None


def test_get_comparable_runs_returns_matching_runs(
    session_factory,
    question_ids,
):
    model_id, benchmark_id, first_run_id, question_id = question_ids

    with session_factory.begin() as db:
        first = db.get(Run, first_run_id)
        first.status = "completed"
        first.settings = dict(DEFAULT_RUN_SETTINGS)

        second = Run(
            model_id=model_id,
            benchmark_id=benchmark_id,
            status="completed",
            settings=dict(DEFAULT_RUN_SETTINGS),
        )
        db.add(second)
        db.flush()

        db.add_all(
            [
                Answer(
                    run_id=first.id,
                    question_id=question_id,
                    response_text="Ankara",
                ),
                Answer(
                    run_id=second.id,
                    question_id=question_id,
                    response_text="İstanbul",
                ),
            ]
        )
        db.flush()

        actual_first, actual_second = get_comparable_runs(
            db,
            first.id,
            second.id,
        )

        assert actual_first.id == first.id
        assert actual_second.id == second.id


def test_compare_runs_returns_both_reports(client, db_session):
    session_factory = sessionmaker(
        bind=db_session.bind,
        join_transaction_mode="create_savepoint",
    )
    model_id, benchmark_id, first_run_id, first_question_id = seed_question(
        session_factory
    )

    with session_factory.begin() as db:
        first = db.get(Run, first_run_id)
        first.status = "completed"
        first.settings = dict(DEFAULT_RUN_SETTINGS)

        question = db.get(Question, first_question_id)
        question.passage = "Birinci okuma metni."
        question.expected_answer = "B"

        other_question = Question(
            benchmark_id=benchmark_id,
            question_text="İkinci soru?",
            passage="İkinci okuma metni.",
            expected_answer="B",
        )
        second = Run(
            model_id=model_id,
            benchmark_id=benchmark_id,
            status="completed",
            settings=dict(DEFAULT_RUN_SETTINGS),
        )
        db.add_all([other_question, second])
        db.flush()

        for run, responses in [
            (first, ["B", "B"]),
            (second, ["B", "C"]),
        ]:
            for question_id, response in zip(
                [first_question_id, other_question.id],
                responses,
                strict=True,
            ):
                answer = Answer(
                    run_id=run.id,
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
                            value=float(response == "B"),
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

        db.flush()

        first.settings = dict(first.settings) | {
            "provider": "llama_cpp",
            "model_identifier": "erk-14b-q4_k_m",
            "quantization": "Q4_K_M",
            "model_sha256": "a" * 64,
        }
        second.settings = dict(second.settings) | {
            "provider": "evren",
            "model_identifier": "gemma-4-31b",
        }
        db.flush()

        result = compare_runs(db, first.id, second.id)

        assert result["first"]["run_id"] == first.id
        assert result["second"]["run_id"] == second.id
        assert result["first"]["accuracy"] == 1.0
        assert result["second"]["accuracy"] == 0.5
        assert result["first"]["confidence_interval"] == (1.0, 1.0)
        assert result["second"]["confidence_interval"] == (0.0, 1.0)
        assert result["settings"] == DEFAULT_RUN_SETTINGS | {
            "generation_method": "free-text-v1",
            "bootstrap_grouping": "passage",
        }

        first_id = first.id
        second_id = second.id

    response = client.get(f"/runs/{first_id}/compare/{second_id}")

    assert response.status_code == 200, response.json()

    data = response.json()
    assert data["first"]["run_id"] == first_id
    assert data["second"]["run_id"] == second_id
    assert data["first"]["accuracy"] == 1.0
    assert data["second"]["accuracy"] == 0.5
    assert data["first"]["confidence_interval"] == [1.0, 1.0]
    assert data["second"]["confidence_interval"] == [0.0, 1.0]
    assert data["settings"] == DEFAULT_RUN_SETTINGS | {
        "generation_method": "free-text-v1",
        "bootstrap_grouping": "passage",
    }
    assert any("hash" in note for note in data["comparison_notes"])
    assert data["first"]["model_settings"]["provider"] == "llama_cpp"
    assert data["second"]["model_settings"]["provider"] == "evren"
    assert "provider" not in data["settings"]
    assert data["accuracy_difference"] == -0.5
    assert data["difference_confidence_interval"] == [-1.0, 0.0]
    assert data["paired_group_count"] == 2
    assert data["difference_direction"] == "second_minus_first"
    assert data["difference_method"] == "paired-grouped-bootstrap-v1"

    reversed_response = client.get(f"/runs/{second_id}/compare/{first_id}")
    assert reversed_response.status_code == 200
    assert reversed_response.json()["accuracy_difference"] == 0.5
    assert reversed_response.json()["difference_confidence_interval"] == [0.0, 1.0]


def test_comparison_endpoint_rejects_different_benchmarks(
    client,
    db_session,
):
    factory = sessionmaker(
        bind=db_session.bind,
        join_transaction_mode="create_savepoint",
    )
    model_id, _, first_run_id, _ = seed_question(factory)

    first = db_session.get(Run, first_run_id)
    first.status = "completed"
    first.settings = dict(DEFAULT_RUN_SETTINGS)

    other_benchmark = Benchmark(name="Başka kıyaslama seti")
    db_session.add(other_benchmark)
    db_session.flush()

    second = Run(
        model_id=model_id,
        benchmark_id=other_benchmark.id,
        status="completed",
        settings=dict(DEFAULT_RUN_SETTINGS),
    )
    db_session.add(second)
    db_session.flush()

    response = client.get(f"/runs/{first.id}/compare/{second.id}")

    assert response.status_code == 409
    assert response.json() == {
        "detail": ("Karşılaştırılacak koşular aynı kıyaslama setini kullanmalı.")
    }
