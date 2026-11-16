from typing import Any

import httpx

from model_client import ModelClientError

LOCAL_GENERATION_SETTINGS = {
    "temperature": 0,
    "max_tokens": 128,
}


class LocalModelClient:
    def __init__(
        self,
        base_url: str,
        model_identifier: str,
        runtime_settings: dict[str, str | int] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model_identifier = model_identifier
        self.runtime_settings = dict(runtime_settings or {})

    def ask(
        self,
        question: str,
        *,
        labels: str | None = None,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        if not question.strip():
            raise ModelClientError("Soru boş olamaz.")

        if max_tokens is not None and (type(max_tokens) is not int or max_tokens <= 0):
            raise ModelClientError("Çıktı token sınırı pozitif bir tamsayı olmalı.")

        payload: dict[str, Any] = {
            "model": self.model_identifier,
            "messages": [{"role": "user", "content": question}],
            **LOCAL_GENERATION_SETTINGS,
            "stream": False,
        }

        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        if labels is not None:
            if labels not in ("ABC", "ABCD", "ABCDE"):
                raise ModelClientError("Seçenek harfleri ABC, ABCD veya ABCDE olmalı.")

            payload["grammar"] = f"root ::= [{labels}]"

        try:
            response = httpx.post(
                f"{self.base_url}/v1/chat/completions",
                json=payload,
                timeout=180.0,
                follow_redirects=False,
            )
        except httpx.TimeoutException:
            raise ModelClientError(
                "Yerel model isteği zaman aşımına uğradı; "
                "işlemin tamamlanıp tamamlanmadığı bilinmiyor."
            ) from None
        except httpx.RequestError:
            raise ModelClientError(
                "Yerel model sunucusuyla iletişim kurulamadı."
            ) from None

        if not response.is_success:
            raise ModelClientError(f"Yerel model HTTP {response.status_code} döndürdü.")

        try:
            data = response.json()
        except ValueError:
            raise ModelClientError("Yerel model geçerli JSON döndürmedi.") from None

        if not isinstance(data, dict):
            raise ModelClientError("Yerel model yanıtının yapısı geçersiz.")
        if data.get("model") != self.model_identifier:
            raise ModelClientError("Yerel model yanıtındaki model kimliği eşleşmiyor.")
        choices = data.get("choices")

        if not isinstance(choices, list) or not choices:
            raise ModelClientError("Yerel model yanıtında seçenek bulunamadı.")

        choice = choices[0]

        if not isinstance(choice, dict):
            raise ModelClientError("Yerel model seçeneğinin yapısı geçersiz.")

        message = choice.get("message")

        if not isinstance(message, dict):
            raise ModelClientError("Yerel model yanıtında mesaj bulunamadı.")

        content = message.get("content")

        if not isinstance(content, str):
            raise ModelClientError("Yerel model yanıtında cevap metni bulunamadı.")
        if not content.strip():
            raise ModelClientError("Yerel model boş cevap döndürdü.")

        finish_reason = choice.get("finish_reason")
        if finish_reason not in ("stop", "length"):
            if finish_reason is None:
                detail = "finish_reason bildirilmedi."
            elif isinstance(finish_reason, str) and finish_reason in (
                "content_filter",
                "tool_calls",
                "function_call",
            ):
                detail = f"finish_reason={finish_reason}."
            else:
                detail = "finish_reason tanınmıyor."
            raise ModelClientError(
                f"Yerel model cevabı normal şekilde tamamlanmadı. {detail}"
            )

        result = {"message": content, "finish_reason": finish_reason}
        if isinstance(data.get("usage"), dict):
            result["usage"] = data["usage"]
        return result
