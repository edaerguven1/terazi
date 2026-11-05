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
        assert "grammar" not in kwargs["json"]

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


@pytest.mark.parametrize("labels", ["ABC", "ABCD", "ABCDE"])
def test_local_client_constrains_output_to_question_labels(monkeypatch, labels):
    def fake_post(url, **kwargs):
        assert kwargs["json"]["grammar"] == f"root ::= [{labels}]"
        assert kwargs["json"]["messages"] == [
            {"role": "user", "content": "Deneme sorusu"}
        ]
        assert kwargs["json"]["temperature"] == 0
        assert kwargs["json"]["max_tokens"] == 128

        return httpx.Response(
            200,
            json={
                "model": "test-model",
                "choices": [
                    {
                        "message": {"content": labels[-1]},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    client = LocalModelClient(
        base_url="http://127.0.0.1:8081",
        model_identifier="test-model",
    )

    assert client.ask("Deneme sorusu", labels=labels) == {"message": labels[-1]}


@pytest.mark.parametrize("labels", ["", "AB", "ABCDEF", "AABC", "ABCD]\nroot ::= ."])
def test_local_client_rejects_invalid_labels_before_request(monkeypatch, labels):
    def unexpected_post(*args, **kwargs):
        pytest.fail("Geçersiz seçenek harfleriyle HTTP isteği yapılmamalı.")

    monkeypatch.setattr(httpx, "post", unexpected_post)
    client = LocalModelClient(
        base_url="http://127.0.0.1:8081",
        model_identifier="test-model",
    )

    with pytest.raises(ModelClientError, match="Seçenek harfleri"):
        client.ask("Deneme sorusu", labels=labels)
