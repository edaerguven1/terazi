import pytest

from models import Question, Run
from run_validation import (
    DEFAULT_RUN_SETTINGS,
    MORPHOLOGY_RUN_SETTINGS,
    get_default_run_settings,
)


@pytest.mark.parametrize(
    ("task_type", "expected_settings"),
    [
        ("reading", DEFAULT_RUN_SETTINGS),
        ("morphology", MORPHOLOGY_RUN_SETTINGS),
    ],
)
def test_default_settings_match_question_type(
    session_factory,
    question_ids,
    task_type,
    expected_settings,
):
    _, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        question = db.get(Question, question_id)
        question.task_type = task_type
        db.flush()

        run = db.get(Run, run_id)
        settings = get_default_run_settings(db, run)

        assert settings == expected_settings
        assert settings is not expected_settings
