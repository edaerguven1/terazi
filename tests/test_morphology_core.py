import copy
from importlib.metadata import version

from turkmorfbench import veri

from models import Question
from morphology_data import convert_turkmorfbench_record, get_morphology_instruction
from question_prompts import build_question_prompt


def test_all_core_records_build_consistent_prompts_without_changing_source():
    records = veri.yukle(katman="cekirdek")
    assert version("turkmorfbench") == "3.8.0"
    assert len(records) == 1836
    source_ids = set()
    categories = set()

    for record in records:
        original = copy.deepcopy(record)
        source_id = f"turkmorfbench:3.8.0:cekirdek:{record['kimlik']}"
        assert source_id not in source_ids
        source_ids.add(source_id)
        item = convert_turkmorfbench_record(record, source_id)
        categories.add(item.category)
        instruction = get_morphology_instruction(item)
        expected_letter = "ABCDE"[item.correct_index]
        question = Question(
            task_type="morphology",
            question_text=instruction,
            expected_answer=expected_letter,
            choices=list(item.choices),
            source_id=source_id,
            source_data=record,
        )

        prompt = build_question_prompt(question)

        assert prompt.endswith("Cevap:")
        assert f"Görev: {instruction}\n" in prompt
        assert f"Gövde: {record['govde']}\n" in prompt
        for label, choice in zip("ABCDE", item.choices):
            assert f"{label}) {choice}" in prompt
        assert record["secenek"]["ABCDE".index(expected_letter)] == record["altin"]
        assert record == original

    assert len(categories) == 14
