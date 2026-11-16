import json
from pathlib import Path

import pytest

from models import Question, Run
from run_validation import (
    DEFAULT_RUN_SETTINGS,
    MORPHOLOGY_RUN_SETTINGS,
    RESPONSE_COMPLETION_RULE,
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


def test_final_protocol_file_matches_run_defaults():
    protocol_path = (
        Path(__file__).resolve().parents[1] / "config" / "final-olcum-protokolu.json"
    )
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))

    assert protocol["protocol_version"] == "final-choice-v3"
    assert protocol["generation_method"] == "free-text-v1"
    assert protocol["parser_rule"] == DEFAULT_RUN_SETTINGS["parser_rule"]
    assert protocol["parser_rule"] == MORPHOLOGY_RUN_SETTINGS["parser_rule"]
    assert (
        DEFAULT_RUN_SETTINGS["response_completion_rule"]
        == MORPHOLOGY_RUN_SETTINGS["response_completion_rule"]
        == RESPONSE_COMPLETION_RULE
    )
    assert protocol["bootstrap"]["repetitions"] == 2000
    assert protocol["bootstrap"]["seed"] == 42
    assert protocol["response_completion_policy"] == {
        "accept_stop": True,
        "accept_nonempty_length_response": True,
        "store_finish_reason": True,
        "score_truncated_response_with_same_parser": True,
        "reject_empty_response": True,
        "reject_other_finish_reasons": True,
    }
