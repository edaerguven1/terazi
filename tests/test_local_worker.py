import pytest

import worker
from local_model_client import LocalModelClient


def test_worker_uses_local_client_without_aigency_token(monkeypatch):
    monkeypatch.setenv("LOCAL_MODEL_BASE_URL", "http://127.0.0.1:8081")
    monkeypatch.setenv("LOCAL_MODEL_IDENTIFIER", "erk-14b-q4_k_m")
    monkeypatch.delenv("AIGENCY_API_TOKEN", raising=False)

    calls = []

    def fake_evaluate_run(session_factory, client):
        assert isinstance(client, LocalModelClient)
        assert client.base_url == "http://127.0.0.1:8081"
        assert client.model_identifier == "erk-14b-q4_k_m"
        assert client.runtime_settings["context_size"] == 2048
        assert client.runtime_settings["quantization"] == "Q4_K_M"
        assert client.runtime_settings["chat_template_sha256"] == (
            "626a0fc2b598e40c600654d7296d919ee78337d836d17bf2e8ae5e153143aefd"
        )

        calls.append(client)
        return []

    monkeypatch.setattr(worker, "evaluate_run", fake_evaluate_run)

    worker.main(provider="llama_cpp")

    assert len(calls) == 1


def test_local_worker_rejects_config_identity_mismatch(monkeypatch):
    monkeypatch.setenv("LOCAL_MODEL_BASE_URL", "http://127.0.0.1:8081")
    monkeypatch.setenv("LOCAL_MODEL_IDENTIFIER", "baska-model")

    def unexpected_evaluate_run(**kwargs):
        pytest.fail("Kimliği uyuşmayan worker kuyruktan iş almamalı.")

    monkeypatch.setattr(worker, "evaluate_run", unexpected_evaluate_run)

    with pytest.raises(ValueError, match="kimliği yapılandırmayla eşleşmiyor"):
        worker.main(provider="llama_cpp")
