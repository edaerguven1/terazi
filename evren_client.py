import logging
import re
import time
from typing import Any

import httpx

from model_client import ModelClientError, RateLimitError

logger = logging.getLogger(__name__)

EVREN_GENERATION_SETTINGS = {
    "temperature": 0,
    "thinking": False,
    "max_tokens": 128,
}

MODEL_ALIASES = {
    "gemma-4-31b": "google/gemma-4-31b",
}

SAFE_FINISH_REASON = re.compile(r"[a-z][a-z0-9_-]{0,31}")


def describe_finish_reason(value: object) -> str:
    if value is None:
        return "finish_reason bildirilmedi"
    if isinstance(value, str) and SAFE_FINISH_REASON.fullmatch(value):
        return f"finish_reason={value}"
    return "tanınmayan finish_reason"


class EvrenClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model_identifier: str,
    ) -> None:
        if not model_identifier.strip() or model_identifier.strip().lower() == "auto":
            raise ModelClientError("EVREN için sabit bir model kimliği gerekli.")

        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model_identifier = model_identifier.strip()

    def ask(self, question: str, *, max_tokens: int | None = None) -> dict[str, Any]:
        if not question.strip():
            raise ModelClientError("Soru boş olamaz.")

        if max_tokens is not None and (type(max_tokens) is not int or max_tokens <= 0):
            raise ModelClientError("Çıktı token sınırı pozitif bir tamsayı olmalı.")

        started_at = time.perf_counter()
        logger.info("EVREN çağrısı başladı: model=%s", self.model_identifier)

        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "X-API-Key": self.api_key,
                    "User-Agent": "Terazi-Staj/0.1",
                },
                json={
                    "model": self.model_identifier,
                    "messages": [{"role": "user", "content": question}],
                    **EVREN_GENERATION_SETTINGS,
                    "max_tokens": EVREN_GENERATION_SETTINGS["max_tokens"]
                    if max_tokens is None
                    else max_tokens,
                    "stream": False,
                },
                timeout=httpx.Timeout(60.0, read=180.0),
                follow_redirects=False,
            )
        except httpx.TimeoutException:
            raise ModelClientError(
                "EVREN isteği zaman aşımına uğradı; "
                "sunucuda işlenip işlenmediği bilinmiyor."
            ) from None
        except httpx.RequestError:
            raise ModelClientError("EVREN servisiyle iletişim kurulamadı.") from None

        if response.status_code == 429:
            raise RateLimitError(retry_after=response.headers.get("Retry-After"))

        if not response.is_success:
            raise ModelClientError(f"EVREN HTTP {response.status_code} döndürdü.")

        try:
            data = response.json()
        except ValueError:
            raise ModelClientError("EVREN geçerli JSON döndürmedi.") from None

        if not isinstance(data, dict):
            raise ModelClientError("EVREN yanıtının yapısı geçersiz.")

        expected_model = MODEL_ALIASES.get(self.model_identifier, self.model_identifier)
        if data.get("model") not in (self.model_identifier, expected_model):
            raise ModelClientError("EVREN yanıtındaki model kimliği eşleşmiyor.")

        choices = data.get("choices")
        if (
            not isinstance(choices, list)
            or not choices
            or not isinstance(choices[0], dict)
        ):
            raise ModelClientError("EVREN yanıtında geçerli seçenek bulunamadı.")

        choice = choices[0]
        message = choice.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ModelClientError("EVREN yanıtında cevap metni bulunamadı.")

        content = message["content"]
        if not content.strip():
            raise ModelClientError("EVREN boş cevap döndürdü.")

        finish_reason = choice.get("finish_reason")
        if finish_reason not in ("stop", "length"):
            raise ModelClientError(
                "EVREN cevabı normal şekilde tamamlanmadı: "
                f"{describe_finish_reason(finish_reason)}."
            )
        if finish_reason == "length":
            logger.warning(
                "EVREN cevabı token sınırında kesildi; ham cevap kaydedilecek: "
                "model=%s",
                data["model"],
            )

        logger.info(
            "EVREN çağrısı başarılı: model=%s sure_s=%.3f",
            data["model"],
            time.perf_counter() - started_at,
        )
        result = {"message": content, "finish_reason": finish_reason}
        if isinstance(data.get("usage"), dict):
            result["usage"] = data["usage"]
        return result
