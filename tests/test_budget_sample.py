import pytest
from turkmorfbench import veri

from benchmark_snapshot import content_hash, snapshot_questions
from experiments.butceli_olcum_hazirla import allocate_quotas, select_sample
from models import Question
from morphology_data import convert_turkmorfbench_record, get_morphology_instruction


def test_quotas_preserve_small_category_and_total():
    assert allocate_quotas({"small": 2, "large": 998}, 100) == {
        "large": 99,
        "small": 1,
    }


def test_sample_excludes_entire_seen_group_and_is_reproducible():
    questions = [
        Question(
            source_id=f"source:{i}",
            task_type="reading",
            question_text="Başkent hangisi?",
            passage=passage,
            choices=["Ankara", "İzmir", "Bursa", "İstanbul"],
            expected_answer="A",
        )
        for i, passage in enumerate(
            ["Görülen", "Görülen", "Yeni A", "Yeni A", "Yeni B"]
        )
    ]
    scope = {
        "task_type": "reading",
        "snapshot": snapshot_questions(questions),
        "questions": [
            {
                "source_id": q.source_id,
                "group_sha256": content_hash(q.passage),
                "seen_in_development": q.passage == "Görülen",
            }
            for q in questions
        ],
    }
    first, _ = select_sample(questions, scope, 2, 42)
    second, _ = select_sample(questions, scope, 2, 42)
    assert [q.source_id for q in first] == [q.source_id for q in second]
    assert {q.passage for q in first} == {"Yeni A", "Yeni B"}
    with pytest.raises(ValueError, match="Yeterli"):
        select_sample(questions, scope, 3, 42)


def test_sample_rejects_changed_source():
    question = Question(
        source_id="q:1", task_type="reading", question_text="Soru", expected_answer="A"
    )
    with pytest.raises(ValueError, match="eşleşmiyor"):
        select_sample([question], {"snapshot": {}}, 1, 42)


def test_morphology_sample_covers_categories_without_repeated_stems():
    questions = []
    for record in veri.yukle(katman="cekirdek"):
        source_id = f"turkmorfbench:3.8.0:cekirdek:{record['kimlik']}"
        item = convert_turkmorfbench_record(record, source_id)
        questions.append(
            Question(
                source_id=source_id,
                task_type="morphology",
                source_data=record,
                question_text=get_morphology_instruction(item),
                choices=list(item.choices),
                expected_answer="ABCDE"[item.correct_index],
            )
        )
    seen_stem = questions[0].source_data["govde"]
    scope = {
        "task_type": "morphology",
        "snapshot": snapshot_questions(questions),
        "questions": [
            {
                "source_id": q.source_id,
                "seen_in_development": q.source_data["govde"] == seen_stem,
            }
            for q in questions
        ],
    }
    selected, quotas = select_sample(questions, scope, 100, 42)
    assert len(selected) == len({q.source_data["govde"] for q in selected}) == 100
    assert seen_stem not in {q.source_data["govde"] for q in selected}
    assert {q.source_data["kova"] for q in selected} == set(quotas)
    assert sum(quotas.values()) == 100
