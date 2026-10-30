import httpx
import pytest

from model_client import AigencyClient, ModelClientError, RateLimitError


def test_ask_returns_answer(monkeypatch):
    def fake_post(*args, **kwargs):
        return httpx.Response(
            status_code=200,
            json={
                "status": True,
                "message": "Ankara",
                "chat_id": "test-chat-id",
            },
        )

    monkeypatch.setattr("model_client.httpx.post", fake_post)

    client = AigencyClient(
        base_url="https://example.test",
        token="fake-test-token",
        assistant_id=16,
    )

    result = client.ask("Türkiye'nin başkenti neresidir?")

    assert result["message"] == "Ankara"
    assert result["chat_id"] == "test-chat-id"


def test_ask_rejects_blank_question(monkeypatch):
    def unexpected_post(*args, **kwargs):
        pytest.fail("Boş soru için HTTP isteği gönderilmemeli.")

    monkeypatch.setattr("model_client.httpx.post", unexpected_post)

    client = AigencyClient(
        base_url="https://example.test",
        token="fake-test-token",
        assistant_id=16,
    )

    with pytest.raises(ModelClientError, match="Soru boş olamaz"):
        client.ask("   ")


def test_ask_rejects_invalid_json(monkeypatch):
    def fake_post(*args, **kwargs):
        return httpx.Response(
            status_code=200,
            text="<html>Beklenmeyen yanıt</html>",
        )

    monkeypatch.setattr("model_client.httpx.post", fake_post)

    client = AigencyClient(
        base_url="https://example.test",
        token="fake-test-token",
        assistant_id=16,
    )

    with pytest.raises(ModelClientError, match="geçerli JSON"):
        client.ask("Merhaba")


def test_ask_handles_timeout(monkeypatch):
    def fake_post(*args, **kwargs):
        raise httpx.ReadTimeout("Test zaman aşımı")

    monkeypatch.setattr("model_client.httpx.post", fake_post)

    client = AigencyClient(
        base_url="https://example.test",
        token="fake-test-token",
        assistant_id=16,
    )

    with pytest.raises(ModelClientError, match="zaman aşımına uğradı"):
        client.ask("Merhaba")


def test_ask_handles_rate_limit_without_retrying(monkeypatch):
    call_count = 0

    def fake_post(*args, **kwargs):
        nonlocal call_count
        call_count += 1

        return httpx.Response(
            status_code=429,
            headers={"Retry-After": "30"},
        )

    monkeypatch.setattr("model_client.httpx.post", fake_post)

    client = AigencyClient(
        base_url="https://example.test",
        token="fake-test-token",
        assistant_id=16,
    )

    with pytest.raises(RateLimitError, match="hız sınırına") as error:
        client.ask("Merhaba")

    assert error.value.retry_after == "30"
    assert call_count == 1
