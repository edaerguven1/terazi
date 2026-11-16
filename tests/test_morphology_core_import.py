import copy
import json
from pathlib import Path

import pytest
from sqlalchemy import func, select

from benchmark_snapshot import snapshot_questions
from experiments.turkmorfbench_cekirdek_yukle import (
    import_core_manifest,
    validate_manifest,
)
from models import Question
from question_prompts import build_question_prompt


@pytest.fixture(scope="module")
def core_manifest():
    path = (
        Path(__file__).resolve().parents[1]
        / "experiments"
        / "turkmorfbench_cekirdek_istemleri.json"
    )
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("field", ["source_sha256", "prompts_sha256"])
def test_manifest_rejects_changed_hash(core_manifest, field):
    changed = copy.deepcopy(core_manifest)
    changed[field] = "0" * 64
    with pytest.raises(ValueError, match="hash veya istem"):
        validate_manifest(changed)


def test_manifest_rejects_changed_prompt(core_manifest):
    changed = copy.deepcopy(core_manifest)
    changed["items"][0]["prompt"] = "Yanlış istem"
    with pytest.raises(ValueError, match="hash veya istem"):
        validate_manifest(changed)


def test_manifest_rejects_incomplete_set(core_manifest):
    changed = copy.deepcopy(core_manifest)
    changed["items"].pop()
    with pytest.raises(ValueError, match="çekirdek hazırlık"):
        validate_manifest(changed)


def test_core_import_is_repeatable_and_checks_existing_data(db_session, core_manifest):
    benchmark_id, inserted, skipped = import_core_manifest(db_session, core_manifest)
    assert (inserted, skipped) == (1836, 0)
    assert (
        db_session.scalar(
            select(func.count(Question.id)).where(Question.benchmark_id == benchmark_id)
        )
        == 1836
    )

    questions = db_session.scalars(
        select(Question).where(Question.benchmark_id == benchmark_id)
    ).all()
    expected = {item["source_id"]: item for item in core_manifest["items"]}
    ordered_questions = sorted(questions, key=lambda question: question.id)
    snapshot = snapshot_questions(ordered_questions)
    assert snapshot["source_sha256"] == core_manifest["source_sha256"]
    assert snapshot["prompts_sha256"] == core_manifest["prompts_sha256"]
    assert snapshot["question_count"] == 1836
    for question in questions:
        item = expected[question.source_id]
        assert question.source_data == item["source_record"]
        assert question.expected_answer == item["expected"]
        assert build_question_prompt(question) == item["prompt"]

    same_id, inserted, skipped = import_core_manifest(db_session, core_manifest)
    assert same_id == benchmark_id
    assert (inserted, skipped) == (0, 1836)

    questions[0].expected_answer = "E" if questions[0].expected_answer != "E" else "A"
    db_session.flush()
    with pytest.raises(ValueError, match="Mevcut soru hazırlık dosyasıyla eşleşmiyor"):
        import_core_manifest(db_session, core_manifest)
