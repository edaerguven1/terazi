import argparse
import json
from importlib.metadata import version
from pathlib import Path
from typing import Any

from turkmorfbench import veri

from benchmark_snapshot import content_hash
from morphology_data import (
    convert_turkmorfbench_record,
    get_morphology_instruction,
)
from prompts import build_morphology_prompt


def build_payload(
    records: list[dict[str, Any]],
    package_version: str,
    scope: str,
) -> dict[str, Any]:
    if scope not in ("ozel-ad", "cekirdek"):
        raise ValueError("Desteklenmeyen hazırlık kapsamı.")

    prepared_items = []
    source_ids = set()

    for record in records:
        if scope == "ozel-ad" and (
            record["kova"] != "istisna_ozel_ad" or record["gorev"] != "yonelme"
        ):
            continue

        source_id = f"turkmorfbench:{package_version}:cekirdek:{record['kimlik']}"
        if source_id in source_ids:
            raise ValueError("Tekrarlanan kaynak kimliği bulundu.")
        source_ids.add(source_id)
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

    if not prepared_items:
        raise ValueError("Hazırlanacak madde bulunamadı.")

    return {
        "manifest_version": 1,
        "package_version": package_version,
        "source_layer": "cekirdek",
        "scope": "istisna_ozel_ad:yonelme" if scope == "ozel-ad" else "cekirdek",
        "prompt_version": "morphology-choice-v1",
        "parser_rule": "single-letter-v1",
        "record_count": len(prepared_items),
        "hash_format": "sha256:json-sort-keys-utf8-compact-v1",
        "source_sha256": content_hash(
            [item["source_record"] for item in prepared_items]
        ),
        "prompts_sha256": content_hash(
            [
                {
                    name: item[name]
                    for name in ("source_id", "prompt", "labels", "expected")
                }
                for item in prepared_items
            ]
        ),
        "items": prepared_items,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scope", choices=["ozel-ad", "cekirdek"], default="ozel-ad")
    args = parser.parse_args()

    package_version = version("turkmorfbench")
    if package_version != "3.8.0":
        raise ValueError("Bu hazırlık turkmorfbench 3.8.0 için sabitlenmiştir.")
    records = veri.yukle(katman="cekirdek")
    payload = build_payload(records, package_version, args.scope)
    expected_count = 1836 if args.scope == "cekirdek" else 92
    if payload["record_count"] != expected_count:
        raise ValueError("Kaynak madde sayısı beklenen kapsamla eşleşmiyor.")

    filename = (
        "turkmorfbench_cekirdek_istemleri.json"
        if args.scope == "cekirdek"
        else "turkmorfbench_ozel_ad_istemleri.json"
    )
    output = Path(__file__).with_name(filename)
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("Hazırlanan madde:", payload["record_count"])
    print("Kaynak SHA-256:", payload["source_sha256"])
    print("İstem SHA-256:", payload["prompts_sha256"])
    print("Dosya:", output)


if __name__ == "__main__":
    main()
