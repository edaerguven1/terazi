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

        calls.append(client)
        return []

    monkeypatch.setattr(worker, "evaluate_run", fake_evaluate_run)

    worker.main(provider="llama_cpp")

    assert len(calls) == 1
