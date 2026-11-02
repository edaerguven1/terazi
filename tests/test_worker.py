import pytest

import worker


@pytest.mark.parametrize(
    ("answer_ids", "expected_output"),
    [
        ([], "Bu asistan için kuyrukta uygun iş yok."),
        ([41, 42], "İşlenen cevap sayısı: 2"),
    ],
)
def test_worker_calls_engine_and_reports_result(
    monkeypatch,
    capsys,
    answer_ids,
    expected_output,
):
    monkeypatch.setenv("AIGENCY_BASE_URL", "https://example.invalid")
    monkeypatch.setenv("AIGENCY_API_TOKEN", "test-token")
    monkeypatch.setenv("AIGENCY_ASSISTANT_ID", "16")

    fake_factory = object()
    fake_client = object()
    calls = []

    def create_fake_client(base_url, token, assistant_id):
        assert base_url == "https://example.invalid"
        assert token == "test-token"
        assert assistant_id == 16

        return fake_client

    def fake_evaluate_run(session_factory, client):
        assert session_factory is fake_factory
        assert client is fake_client
        calls.append("called")

        return answer_ids

    monkeypatch.setattr(worker, "SessionLocal", fake_factory)
    monkeypatch.setattr(worker, "AigencyClient", create_fake_client)
    monkeypatch.setattr(worker, "evaluate_run", fake_evaluate_run)

    worker.main()

    assert calls == ["called"]
    assert expected_output in capsys.readouterr().out
