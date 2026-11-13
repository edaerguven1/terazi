import copy

import pytest
from turkmorfbench import veri

from experiments.turkmorfbench_hazirla import build_payload


def test_core_manifest_is_complete_and_reproducible():
    records = veri.yukle(katman="cekirdek")
    first = build_payload(records, "3.8.0", "cekirdek")
    second = build_payload(records, "3.8.0", "cekirdek")

    assert first == second
    assert first["record_count"] == len(first["items"]) == 1836
    assert first["scope"] == "cekirdek"
    assert len(first["source_sha256"]) == len(first["prompts_sha256"]) == 64
    assert [item["source_record"] for item in first["items"]] == records


def test_proper_noun_scope_preserves_existing_subset():
    payload = build_payload(veri.yukle(katman="cekirdek"), "3.8.0", "ozel-ad")
    assert payload["record_count"] == 92
    assert payload["scope"] == "istisna_ozel_ad:yonelme"
    assert all(
        item["source_record"]["kova"] == "istisna_ozel_ad"
        and item["source_record"]["gorev"] == "yonelme"
        for item in payload["items"]
    )


def test_metadata_change_affects_source_hash_only():
    record = copy.deepcopy(veri.yukle(katman="cekirdek")[0])
    original = build_payload([record], "3.8.0", "cekirdek")
    changed = copy.deepcopy(record)
    changed["gercek"] = not changed["gercek"]

    updated = build_payload([changed], "3.8.0", "cekirdek")

    assert updated["source_sha256"] != original["source_sha256"]
    assert updated["prompts_sha256"] == original["prompts_sha256"]


def test_choice_order_change_affects_both_hashes():
    record = copy.deepcopy(veri.yukle(katman="cekirdek")[0])
    original = build_payload([record], "3.8.0", "cekirdek")
    changed = copy.deepcopy(record)
    changed["secenek"] = list(reversed(changed["secenek"]))
    changed["altin_sira"] = changed["secenek"].index(changed["altin"])

    updated = build_payload([changed], "3.8.0", "cekirdek")

    assert updated["source_sha256"] != original["source_sha256"]
    assert updated["prompts_sha256"] != original["prompts_sha256"]


def test_prompt_change_affects_prompt_hash(monkeypatch):
    records = veri.yukle(katman="cekirdek")[:1]
    original = build_payload(records, "3.8.0", "cekirdek")
    monkeypatch.setattr(
        "experiments.turkmorfbench_hazirla.build_morphology_prompt",
        lambda **kwargs: "Değiştirilmiş istem",
    )

    updated = build_payload(records, "3.8.0", "cekirdek")

    assert updated["source_sha256"] == original["source_sha256"]
    assert updated["prompts_sha256"] != original["prompts_sha256"]


def test_duplicate_source_id_is_rejected():
    record = veri.yukle(katman="cekirdek")[0]
    with pytest.raises(ValueError, match="Tekrarlanan kaynak kimliği"):
        build_payload([record, record], "3.8.0", "cekirdek")
