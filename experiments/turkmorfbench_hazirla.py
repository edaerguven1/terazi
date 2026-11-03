import json
from importlib.metadata import version
from pathlib import Path

from turkmorfbench import veri

from morphology_data import (
    convert_turkmorfbench_record,
    get_morphology_instruction,
)
from prompts import build_morphology_prompt


def main() -> None:
    package_version = version("turkmorfbench")
    records = veri.yukle(katman="cekirdek")
    prepared_items = []

    for record in records:
        if record["kova"] != "istisna_ozel_ad" or record["gorev"] != "yonelme":
            continue

        source_id = f"turkmorfbench:{package_version}:cekirdek:{record['kimlik']}"
        question = convert_turkmorfbench_record(record, source_id)
        labels = "ABCDE"[: len(question.choices)]

        prepared_items.append(
            {
                "source_id": source_id,
                "source_record": record,
                "prompt": build_morphology_prompt(
                    stem=question.stem,
                    instruction=get_morphology_instruction(question),
                    choices=question.choices,
                    pronunciation=question.pronunciation,
                ),
                "labels": labels,
                "expected": labels[question.correct_index],
            }
        )

    payload = {
        "package_version": package_version,
        "source_layer": "cekirdek",
        "scope": "istisna_ozel_ad:yonelme",
        "prompt_version": "morphology-choice-v1",
        "parser_rule": "single-letter-v1",
        "items": prepared_items,
    }

    output = Path(__file__).with_name("turkmorfbench_ozel_ad_istemleri.json")
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("Hazırlanan madde:", len(prepared_items))
    print("Dosya:", output)


if __name__ == "__main__":
    main()
