import logging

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


def test_get_credit_retries_connection_error(monkeypatch):
    call_count = 0
    waits = []

    def fake_get(*args, **kwargs):
        nonlocal call_count
        call_count += 1

        if call_count == 1:
            raise httpx.ConnectError("Test bağlantı hatası")

        return httpx.Response(
            status_code=200,
            json={"credit": 100000},
        )

    monkeypatch.setattr("model_client.httpx.get", fake_get)
    monkeypatch.setattr("model_client.time.sleep", waits.append)

    client = AigencyClient(
        base_url="https://example.test",
        token="fake-test-token",
        assistant_id=16,
    )

    result = client.get_credit()

    assert result["credit"] == 100000
    assert call_count == 2
    assert waits == [1]


def test_get_credit_stops_after_three_attempts(monkeypatch):
    call_count = 0
    waits = []

    def fake_get(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        raise httpx.ConnectError("Test bağlantı hatası")

    monkeypatch.setattr("model_client.httpx.get", fake_get)
    monkeypatch.setattr("model_client.time.sleep", waits.append)

    client = AigencyClient(
        base_url="https://example.test",
        token="fake-test-token",
        assistant_id=16,
    )

    with pytest.raises(ModelClientError, match="3 denemede"):
        client.get_credit()

    assert call_count == 3
    assert waits == [1, 2]


def test_get_credit_does_not_retry_401(monkeypatch):
    call_count = 0
    waits = []

    def fake_get(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return httpx.Response(status_code=401)

    monkeypatch.setattr("model_client.httpx.get", fake_get)
    monkeypatch.setattr("model_client.time.sleep", waits.append)

    client = AigencyClient(
        base_url="https://example.test",
        token="fake-test-token",
        assistant_id=16,
    )

    with pytest.raises(ModelClientError, match="HTTP 401"):
        client.get_credit()

    assert call_count == 1
    assert waits == []


@pytest.mark.parametrize(
    "response_data",
    [
        {
            "status": False,
            "message": "İşlem başarısız",
            "chat_id": "test-chat-id",
        },
        {
            "status": True,
            "chat_id": "test-chat-id",
        },
        {
            "status": True,
            "message": "Ankara",
        },
    ],
)
def test_ask_rejects_unsuccessful_or_incomplete_response(
    monkeypatch,
    response_data,
):
    def fake_post(*args, **kwargs):
        return httpx.Response(
            status_code=200,
            json=response_data,
        )

    monkeypatch.setattr("model_client.httpx.post", fake_post)

    client = AigencyClient(
        base_url="https://example.test",
        token="fake-test-token",
        assistant_id=16,
    )

    with pytest.raises(ModelClientError):
        client.ask("Merhaba")


@pytest.mark.parametrize("status_code", [400, 401, 403, 500])
def test_ask_rejects_http_error_without_retrying(monkeypatch, status_code):
    call_count = 0

    def fake_post(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return httpx.Response(status_code=status_code)

    monkeypatch.setattr("model_client.httpx.post", fake_post)

    client = AigencyClient(
        base_url="https://example.test",
        token="fake-test-token",
        assistant_id=16,
    )

    with pytest.raises(ModelClientError, match=f"HTTP {status_code}"):
        client.ask("Merhaba")

    assert call_count == 1


@pytest.mark.parametrize("status_code", [502, 503, 504])
def test_get_credit_retries_temporary_http_error(monkeypatch, status_code):
    call_count = 0
    waits = []

    def fake_get(*args, **kwargs):
        nonlocal call_count
        call_count += 1

        if call_count == 1:
            return httpx.Response(status_code=status_code)

        return httpx.Response(
            status_code=200,
            json={"credit": 100000},
        )

    monkeypatch.setattr("model_client.httpx.get", fake_get)
    monkeypatch.setattr("model_client.time.sleep", waits.append)

    client = AigencyClient(
        base_url="https://example.test",
        token="fake-test-token",
        assistant_id=16,
    )

    result = client.get_credit()

    assert result["credit"] == 100000
    assert call_count == 2
    assert waits == [1]


def test_get_credit_preserves_rate_limit_without_retrying(monkeypatch):
    call_count = 0
    waits = []

    def fake_get(*args, **kwargs):
        nonlocal call_count
        call_count += 1

        return httpx.Response(
            status_code=429,
            headers={"Retry-After": "30"},
        )

    monkeypatch.setattr("model_client.httpx.get", fake_get)
    monkeypatch.setattr("model_client.time.sleep", waits.append)

    client = AigencyClient(
        base_url="https://example.test",
        token="fake-test-token",
        assistant_id=16,
    )

    with pytest.raises(RateLimitError) as error:
        client.get_credit()

    assert error.value.retry_after == "30"
    assert call_count == 1
    assert waits == []


@pytest.mark.parametrize("timeout", [False, True])
def test_ask_logs_without_exposing_sensitive_data(
    monkeypatch,
    caplog,
    timeout,
):
    token = "fake-secret-token"
    question = "Özel test sorusu"
    answer = "Özel test cevabı"
    base_url = "https://example.test"

    def fake_post(*args, **kwargs):
        if timeout:
            raise httpx.ReadTimeout("Test zaman aşımı")

        return httpx.Response(
            status_code=200,
            json={
                "status": True,
                "message": answer,
                "chat_id": "test-chat-id",
            },
        )

    monkeypatch.setattr("model_client.httpx.post", fake_post)
    caplog.set_level(logging.INFO, logger="model_client")

    client = AigencyClient(
        base_url=base_url,
        token=token,
        assistant_id=16,
    )

    if timeout:
        with pytest.raises(ModelClientError):
            client.ask(question)
    else:
        client.ask(question)

    assert "Model çağrısı başladı" in caplog.text

    if timeout:
        assert "Model çağrısı başarısız" in caplog.text
    else:
        assert "Model çağrısı başarılı" in caplog.text

    for sensitive_value in (token, base_url, question, answer):
        assert sensitive_value not in caplog.text
