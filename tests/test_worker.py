import pytest

import worker
from run_validation import RunConfigurationError


@pytest.mark.parametrize(
    ("provider", "key"),
    [("aigency", "AIGENCY_API_TOKEN"), ("evren", "EVREN_API_KEY")],
)
@pytest.mark.parametrize("value", [None, "", "   ", "CHANGE_ME"])
def test_worker_rejects_missing_credentials_before_claiming_run(
    monkeypatch, provider, key, value
):
    monkeypatch.setenv("AIGENCY_BASE_URL", "https://example.invalid")
    monkeypatch.setenv("EVREN_BASE_URL", "https://example.invalid/v1")
    if value is None:
        monkeypatch.delenv(key, raising=False)
    else:
        monkeypatch.setenv(key, value)

    def unexpected_evaluate_run(**kwargs):
        pytest.fail("Anahtar eksikken koşu sahiplenilmemeli.")

    monkeypatch.setattr(worker, "evaluate_run", unexpected_evaluate_run)
    with pytest.raises(ValueError, match=key):
        worker.main(provider=provider)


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


def test_watch_processes_work_then_waits(monkeypatch, capsys):
    monkeypatch.setenv("AIGENCY_BASE_URL", "https://example.invalid")
    monkeypatch.setenv("AIGENCY_API_TOKEN", "test-token")
    monkeypatch.setenv("AIGENCY_ASSISTANT_ID", "16")

    results = iter([[41], []])
    calls = []
    waits = []

    def fake_evaluate_run(session_factory, client):
        calls.append("called")
        return next(results)

    def fake_sleep(seconds):
        waits.append(seconds)
        raise KeyboardInterrupt

    monkeypatch.setattr(worker, "SessionLocal", object())
    monkeypatch.setattr(
        worker,
        "AigencyClient",
        lambda **kwargs: object(),
    )
    monkeypatch.setattr(worker, "evaluate_run", fake_evaluate_run)
    monkeypatch.setattr(worker.time, "sleep", fake_sleep)

    with pytest.raises(KeyboardInterrupt):
        worker.main(watch=True)

    assert calls == ["called", "called"]
    assert waits == [2]
    assert "İşlenen cevap sayısı: 1" in capsys.readouterr().out


def test_watch_continues_after_invalid_run(monkeypatch, capsys):
    monkeypatch.setenv("AIGENCY_BASE_URL", "https://example.invalid")
    monkeypatch.setenv("AIGENCY_API_TOKEN", "test-token")
    monkeypatch.setenv("AIGENCY_ASSISTANT_ID", "16")

    results = iter(
        [
            RunConfigurationError("Kıyaslama setinde soru yok."),
            [41],
            [],
        ]
    )
    calls = []

    def fake_evaluate_run(session_factory, client):
        calls.append("called")
        result = next(results)

        if isinstance(result, Exception):
            raise result

        return result

    def fake_sleep(seconds):
        assert seconds == 2
        raise KeyboardInterrupt

    monkeypatch.setattr(worker, "SessionLocal", object())
    monkeypatch.setattr(
        worker,
        "AigencyClient",
        lambda **kwargs: object(),
    )
    monkeypatch.setattr(worker, "evaluate_run", fake_evaluate_run)
    monkeypatch.setattr(worker.time, "sleep", fake_sleep)

    with pytest.raises(KeyboardInterrupt):
        worker.main(watch=True)

    assert len(calls) == 3
    assert "İşlenen cevap sayısı: 1" in capsys.readouterr().out
