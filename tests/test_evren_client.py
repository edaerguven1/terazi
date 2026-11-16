import httpx
import pytest

from evren_client import EvrenClient
from model_client import ModelClientError, RateLimitError


@pytest.fixture
def evren_client():
    return EvrenClient(
        base_url="https://example.test/v1/",
        api_key="test-secret",
        model_identifier="gemma-4-31b",
    )


def valid_response(model="google/gemma-4-31b", content="Ankara", finish_reason="stop"):
    return {
        "model": model,
        "choices": [{"message": {"content": content}, "finish_reason": finish_reason}],
    }


@pytest.mark.parametrize("model", ["gemma-4-31b", "google/gemma-4-31b"])
def test_evren_client_preserves_answer_and_sends_settings(
    monkeypatch, evren_client, model
):
    calls = []

    def fake_post(url, **kwargs):
        calls.append(url)
        assert url == "https://example.test/v1/chat/completions"
        assert kwargs["headers"]["X-API-Key"] == "test-secret"
        assert kwargs["json"] == {
            "model": "gemma-4-31b",
            "messages": [{"role": "user", "content": "Başkent?"}],
            "temperature": 0,
            "thinking": False,
            "max_tokens": 128,
            "stream": False,
        }
        timeout = kwargs["timeout"]
        assert timeout.read == 180.0
        assert timeout.connect == timeout.write == timeout.pool == 60.0
        assert kwargs["follow_redirects"] is False
        return httpx.Response(
            200, json=valid_response(model=model, content=" Ankara\n")
        )

    monkeypatch.setattr(httpx, "post", fake_post)

    assert evren_client.ask("Başkent?") == {
        "message": " Ankara\n",
        "finish_reason": "stop",
    }
    assert len(calls) == 1


@pytest.mark.parametrize("model", [None, "other-model", "google/gemma-4-31b-other"])
def test_evren_client_rejects_different_model(monkeypatch, evren_client, model):
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: httpx.Response(200, json=valid_response(model)),
    )

    with pytest.raises(ModelClientError, match="model kimliği eşleşmiyor"):
        evren_client.ask("Başkent?")


@pytest.mark.parametrize(
    ("finish_reason", "message"),
    [
        ("content_filter", "finish_reason=content_filter"),
        (None, "finish_reason bildirilmedi"),
    ],
)
def test_evren_client_rejects_unfinished_answer(
    monkeypatch, evren_client, finish_reason, message
):
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: httpx.Response(
            200, json=valid_response(finish_reason=finish_reason)
        ),
    )

    with pytest.raises(ModelClientError, match=message):
        evren_client.ask("Başkent?")


def test_evren_client_preserves_length_limited_answer(monkeypatch, evren_client):
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: httpx.Response(
            200,
            json=valid_response(content="B) Ankara ve devamı", finish_reason="length"),
        ),
    )

    assert evren_client.ask("Başkent?") == {
        "message": "B) Ankara ve devamı",
        "finish_reason": "length",
    }


def test_evren_client_does_not_echo_unsafe_finish_reason(monkeypatch, evren_client):
    unsafe_reason = "length\nEVREN_API_KEY=test-secret"
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: httpx.Response(
            200, json=valid_response(finish_reason=unsafe_reason)
        ),
    )

    with pytest.raises(ModelClientError, match="tanınmayan finish_reason") as error:
        evren_client.ask("Başkent?")

    assert unsafe_reason not in str(error.value)
    assert "test-secret" not in str(error.value)


@pytest.mark.parametrize(
    "data",
    [
        [],
        {"model": "google/gemma-4-31b"},
        {"model": "google/gemma-4-31b", "choices": []},
        {"model": "google/gemma-4-31b", "choices": [None]},
        {"model": "google/gemma-4-31b", "choices": [{}]},
        valid_response(content=None),
        valid_response(content="   "),
    ],
)
def test_evren_client_rejects_invalid_response(monkeypatch, evren_client, data):
    monkeypatch.setattr(
        httpx, "post", lambda *args, **kwargs: httpx.Response(200, json=data)
    )

    with pytest.raises(ModelClientError):
        evren_client.ask("Başkent?")


def test_evren_client_rejects_invalid_json(monkeypatch, evren_client):
    monkeypatch.setattr(
        httpx, "post", lambda *args, **kwargs: httpx.Response(200, text="invalid JSON")
    )

    with pytest.raises(ModelClientError, match="geçerli JSON"):
        evren_client.ask("Başkent?")


@pytest.mark.parametrize("status", [400, 401, 403, 429, 503])
def test_evren_client_does_not_retry_http_errors(monkeypatch, evren_client, status):
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(1)
        return httpx.Response(status, headers={"Retry-After": "12"})

    monkeypatch.setattr(httpx, "post", fake_post)

    with pytest.raises(ModelClientError) as error:
        evren_client.ask("Başkent?")

    if status == 429:
        assert isinstance(error.value, RateLimitError)
        assert error.value.retry_after == "12"
    assert len(calls) == 1
    assert "test-secret" not in str(error.value)


@pytest.mark.parametrize("error_type", [httpx.ReadTimeout, httpx.ConnectError])
def test_evren_client_does_not_retry_network_errors(
    monkeypatch, evren_client, error_type
):
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(1)
        raise error_type("test-secret")

    monkeypatch.setattr(httpx, "post", fake_post)

    with pytest.raises(ModelClientError) as error:
        evren_client.ask("Başkent?")

    assert len(calls) == 1
    assert "test-secret" not in str(error.value)


def test_evren_client_rejects_blank_question_before_request(monkeypatch, evren_client):
    def unexpected_post(*args, **kwargs):
        pytest.fail("Boş soru gönderilmemeli.")

    monkeypatch.setattr(httpx, "post", unexpected_post)
    with pytest.raises(ModelClientError, match="Soru boş"):
        evren_client.ask("  ")


@pytest.mark.parametrize("model", ["", "  ", "auto", " AUTO "])
def test_evren_client_requires_fixed_model(model):
    with pytest.raises(ModelClientError, match="sabit bir model kimliği"):
        EvrenClient("https://example.test/v1", "test-secret", model)


def test_evren_client_preserves_provider_usage(monkeypatch, evren_client):
    usage = {
        "prompt_tokens": 31,
        "completion_tokens": 3,
        "total_tokens": 34,
        "completion_tokens_details": {"reasoning_tokens": 0},
        "evren": {"credits_held_cr": "0.0000"},
    }
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: httpx.Response(
            200, json=valid_response() | {"usage": usage}
        ),
    )

    assert evren_client.ask("Başkent?")["usage"] == usage
