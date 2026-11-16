from models import Question
from morphology_data import (
    convert_turkmorfbench_record,
    get_morphology_instruction,
)
from prompts import build_morphology_prompt, build_reading_prompt


def build_question_prompt(question: Question) -> str:
    if question.task_type == "reading":
        if question.choices is None:
            return question.question_text

        if question.passage is None:
            raise ValueError("Seçenekli sorunun okuma metni eksik.")

        return build_reading_prompt(
            passage=question.passage,
            question=question.question_text,
            choices=question.choices,
        )

    if question.task_type == "morphology":
        if not isinstance(question.source_data, dict) or not question.source_id:
            raise ValueError("Morfoloji sorusunun kaynak verisi eksik.")

        item = convert_turkmorfbench_record(
            question.source_data,
            question.source_id,
        )
        labels = "ABCDE"[: len(item.choices)]
        instruction = get_morphology_instruction(item)

        if (
            question.choices != list(item.choices)
            or question.expected_answer != labels[item.correct_index]
            or question.question_text != instruction
        ):
            raise ValueError("Kayıtlı morfoloji sorusu kaynak verisiyle eşleşmiyor.")

        return build_morphology_prompt(
            stem=item.stem,
            instruction=instruction,
            choices=item.choices,
            pronunciation=item.pronunciation,
        )

    raise ValueError("Desteklenmeyen soru türü.")
