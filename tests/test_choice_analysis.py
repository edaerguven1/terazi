import copy

import pytest
from sqlalchemy import select

from benchmark_snapshot import snapshot_questions
from choice_analysis import analyze_saved_choices
from models import Answer, Question, Run, Score
from run_validation import DEFAULT_RUN_SETTINGS


@pytest.fixture
def analysis_session(session_factory):
    with session_factory() as session:
        yield session


def test_additional_analysis_preserves_original_records(analysis_session, question_ids):
    db_session = analysis_session
    _, benchmark_id, run_id, question_id = question_ids
    run = db_session.get(Run, run_id)
    run.status = "completed"
    run.settings = dict(DEFAULT_RUN_SETTINGS) | {"parser_rule": "single-letter-v1"}
    first = db_session.get(Question, question_id)
    first.passage = "Birinci bağımsız metin."
    first.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
    first.expected_answer = "B"
    second = Question(
        benchmark_id=benchmark_id,
        question_text="İkinci soru",
        passage="İkinci bağımsız metin.",
        task_type="reading",
        choices=["Bir", "İki", "Üç", "Dört"],
        expected_answer="C",
    )
    db_session.add(second)
    db_session.flush()
    run.settings = (
        dict(DEFAULT_RUN_SETTINGS)
        | {"parser_rule": "single-letter-v1"}
        | snapshot_questions([first, second])
    )
    answers = [
        Answer(run_id=run_id, question_id=first.id, response_text="B) Ankara"),
        Answer(run_id=run_id, question_id=second.id, response_text="A, C, D."),
    ]
    db_session.add_all(answers)
    db_session.flush()
    for answer in answers:
        db_session.add_all(
            Score(answer_id=answer.id, metric_name=name, value=0.0)
            for name in ("accuracy", "format_valid")
        )
    db_session.flush()
    original_settings = copy.deepcopy(run.settings)
    original_responses = [a.response_text for a in answers]
    before = db_session.execute(
        select(Score.answer_id, Score.metric_name, Score.value).order_by(Score.id)
    ).all()

    report = analyze_saved_choices(db_session, run_id)

    assert report["post_hoc"] is True
    assert report["parser_rule"] == "leading-choice-v2"
    assert report["analysis_version"] == "choice-analysis-v2"
    assert report["selection_accuracy"] == 0.5
    assert report["unresolved"] == 1
    assert report["original_strict_accuracy"] == 0.0
    assert report["original_strict_format_valid_rate"] == 0.0
    assert report["confidence_interval"] == (0.0, 1.0)
    assert report["answers"][0]["extracted_choice"] == "B"
    assert report["answers"][1]["extracted_choice"] is None
    assert run.settings == original_settings
    assert [a.response_text for a in answers] == original_responses
    assert not db_session.dirty and not db_session.new and not db_session.deleted
    assert (
        db_session.execute(
            select(Score.answer_id, Score.metric_name, Score.value).order_by(Score.id)
        ).all()
        == before
    )
    first.expected_answer = "D"
    db_session.flush()
    with pytest.raises(ValueError, match="hash bilgileri eşleşmiyor"):
        analyze_saved_choices(db_session, run_id)


def test_analysis_rejects_unfinished_run(analysis_session, question_ids):
    _, _, run_id, _ = question_ids
    with pytest.raises(ValueError, match="tamamlanmış olmalı"):
        analyze_saved_choices(analysis_session, run_id)
