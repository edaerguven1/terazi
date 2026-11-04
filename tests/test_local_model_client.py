import httpx
import pytest

from local_model_client import LocalModelClient
from model_client import ModelClientError


def test_local_client_returns_raw_answer(monkeypatch):
    raw_answer = "<think>\n\n</think>\n\nAnkara."

    def fake_post(url, **kwargs):
        assert url == "http://127.0.0.1:8081/v1/chat/completions"
        assert kwargs["json"]["model"] == "erk-14b-q4_k_m"
        assert kwargs["json"]["messages"] == [
            {"role": "user", "content": "Türkiye'nin başkenti?"}
        ]
        assert kwargs["json"]["temperature"] == 0
        assert kwargs["json"]["stream"] is False

        return httpx.Response(
            200,
            json={
                "model": "erk-14b-q4_k_m",
                "choices": [
                    {
                        "message": {"content": raw_answer},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx, "post", fake_post)

    client = LocalModelClient(
        base_url="http://127.0.0.1:8081",
        model_identifier="erk-14b-q4_k_m",
    )

    result = client.ask("Türkiye'nin başkenti?")

    assert result["message"] == raw_answer


def test_local_client_rejects_truncated_answer(monkeypatch):
    def fake_post(url, **kwargs):
        return httpx.Response(
            200,
            json={
                "model": "erk-14b-q4_k_m",
                "choices": [
                    {
                        "message": {"content": "<think>\nSoruyu"},
                        "finish_reason": "length",
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx, "post", fake_post)

    client = LocalModelClient(
        base_url="http://127.0.0.1:8081",
        model_identifier="erk-14b-q4_k_m",
    )

    with pytest.raises(ModelClientError, match="normal şekilde tamamlanmadı"):
        client.ask("Türkiye'nin başkenti?")


def test_local_client_rejects_different_model(monkeypatch):
    def fake_post(url, **kwargs):
        return httpx.Response(
            200,
            json={
                "model": "baska-model",
                "choices": [
                    {
                        "message": {"content": "Ankara"},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx, "post", fake_post)

    client = LocalModelClient(
        base_url="http://127.0.0.1:8081",
        model_identifier="erk-14b-q4_k_m",
    )

    with pytest.raises(ModelClientError, match="model kimliği eşleşmiyor"):
        client.ask("Türkiye'nin başkenti?")
