import hashlib
import json
from collections.abc import Sequence

from models import Question
from question_prompts import build_question_prompt

SNAPSHOT_FIELDS = ("source_sha256", "prompts_sha256", "question_count")


def content_hash(value: object) -> str:
    canonical = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def snapshot_questions(questions: Sequence[Question]) -> dict[str, str | int]:
    if not questions:
        raise ValueError("Kıyaslama setinde soru yok.")

    records = []
    prompts = []
    for question in questions:
        records.append(
            question.source_data
            if question.task_type == "morphology"
            else {
                "source_id": question.source_id,
                "task_type": question.task_type,
                "question_text": question.question_text,
                "passage": question.passage,
                "choices": question.choices,
                "expected_answer": question.expected_answer,
                "source_data": question.source_data,
            }
        )
        prompts.append(
            {
                "source_id": question.source_id,
                "prompt": build_question_prompt(question),
                "labels": "ABCDE"[: len(question.choices or [])],
                "expected": question.expected_answer,
            }
        )

    return {
        "source_sha256": content_hash(records),
        "prompts_sha256": content_hash(prompts),
        "question_count": len(questions),
    }
