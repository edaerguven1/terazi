import json
from pathlib import Path

import pytest

from local_model_config import load_local_model_config

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "yerel_erk.json"


def test_local_model_config_loads_verified_template():
    settings = load_local_model_config(
        CONFIG_PATH,
        project_root=PROJECT_ROOT,
    )

    assert settings["model_identifier"] == "erk-14b-q4_k_m"
    assert settings["context_size"] == 2048


def test_local_model_config_rejects_wrong_template_hash(tmp_path):
    settings = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    settings["chat_template_sha256"] = "0" * 64

    incorrect_config = tmp_path / "incorrect.json"
    incorrect_config.write_text(
        json.dumps(settings),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Şablon SHA-256"):
        load_local_model_config(
            incorrect_config,
            project_root=PROJECT_ROOT,
        )
