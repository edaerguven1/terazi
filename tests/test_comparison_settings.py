import pytest

from comparison_service import comparison_notes, validate_comparison
from models import Run
from run_validation import DEFAULT_RUN_SETTINGS


@pytest.fixture
def comparable_pair():
    settings = DEFAULT_RUN_SETTINGS | {
        "source_sha256": "a" * 64,
        "prompts_sha256": "b" * 64,
        "question_count": 40,
        "temperature": 0,
        "max_tokens": 128,
        "thinking": False,
    }
    return tuple(
        Run(
            id=index,
            model_id=index,
            benchmark_id=1,
            status="completed",
            settings=dict(settings),
        )
        for index in [1, 2]
    )


@pytest.mark.parametrize(
    "field",
    [
        "provider",
        "model_identifier",
        "model_repository",
        "model_revision",
        "model_file",
        "model_sha256",
        "quantization",
        "runtime_version",
        "context_size",
        "gpu_layers",
        "chat_template_file",
        "chat_template_source_revision",
        "chat_template_sha256",
    ],
)
def test_model_metadata_can_differ(comparable_pair, field):
    first, second = comparable_pair
    first.settings = first.settings | {field: "birinci"}
    second.settings = second.settings | {field: "ikinci"}

    assert validate_comparison(first, second) is None
    assert any("dağıtım koşulları" in note for note in comparison_notes(first, second))


@pytest.mark.parametrize(
    ("field", "changed"),
    [
        ("prompt_version", "reading-v2"),
        ("parser_rule", "lenient-v1"),
        ("source_sha256", "c" * 64),
        ("prompts_sha256", "d" * 64),
        ("question_count", 41),
        ("bootstrap_seed", 43),
        ("bootstrap_repetitions", 3000),
        ("bootstrap_grouping", "stem"),
        ("generation_method", "grammar-choice-v1"),
    ],
)
def test_common_method_must_match(comparable_pair, field, changed):
    first, second = comparable_pair
    second.settings = second.settings | {field: changed}
    with pytest.raises(ValueError, match="yöntem ayarları eşleşmeli"):
        validate_comparison(first, second)


@pytest.mark.parametrize(
    ("field", "changed"),
    [("temperature", 1), ("max_tokens", 256), ("thinking", True)],
)
def test_known_generation_difference_is_rejected(comparable_pair, field, changed):
    first, second = comparable_pair
    second.settings = second.settings | {field: changed}
    with pytest.raises(ValueError, match=field):
        validate_comparison(first, second)


@pytest.mark.parametrize(
    ("field", "label"),
    [
        ("temperature", "Sıcaklık"),
        ("max_tokens", "Çıktı token sınırı"),
        ("thinking", "Düşünme modu"),
    ],
)
@pytest.mark.parametrize("missing_side", [0, 1])
def test_missing_generation_setting_is_disclosed(
    comparable_pair, field, label, missing_side
):
    first, second = comparable_pair
    comparable_pair[missing_side].settings.pop(field)
    assert validate_comparison(first, second) is None
    assert any(label in note for note in comparison_notes(first, second))


def test_known_matching_conditions_need_no_warning(comparable_pair):
    assert validate_comparison(*comparable_pair) is None
    assert comparison_notes(*comparable_pair) == []


def test_legacy_hash_absence_is_disclosed():
    runs = [
        Run(
            id=index,
            model_id=index,
            benchmark_id=1,
            status="completed",
            settings=dict(DEFAULT_RUN_SETTINGS),
        )
        for index in [1, 2]
    ]
    assert validate_comparison(*runs) is None
    assert any("hash" in note for note in comparison_notes(*runs))


@pytest.mark.parametrize("field", ["source_sha256", "prompts_sha256", "question_count"])
def test_partial_snapshot_is_rejected(comparable_pair, field):
    first, second = comparable_pair
    second.settings.pop(field)
    with pytest.raises(ValueError, match="hash bilgileri eksik"):
        validate_comparison(first, second)


def test_unknown_setting_is_not_silently_ignored(comparable_pair):
    first, second = comparable_pair
    second.settings["new_protocol_setting"] = "changed"
    with pytest.raises(ValueError, match="yöntem ayarları eşleşmeli"):
        validate_comparison(first, second)
