import logging
import time
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class ModelClientError(Exception):
    """Model servisiyle iletişim sırasında oluşan hata."""


class RateLimitError(ModelClientError):
    """API'nin istek hız sınırına ulaşıldı."""

    def __init__(self, retry_after: str | None = None) -> None:
        super().__init__("API hız sınırına ulaşıldı. Daha sonra tekrar deneyin.")
        self.retry_after = retry_after


class AigencyClient:
    def __init__(
        self,
        base_url: str,
        token: str,
        assistant_id: int,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.assistant_id = assistant_id

    def ask(self, question: str) -> dict[str, Any]:
        started_at = time.perf_counter()

        logger.info(
            "Model çağrısı başladı: assistant_id=%s",
            self.assistant_id,
        )

        try:
            result = self._ask_once(question)
        except ModelClientError as exc:
            elapsed = time.perf_counter() - started_at

            logger.warning(
                "Model çağrısı başarısız: assistant_id=%s hata_turu=%s sure_s=%.3f",
                self.assistant_id,
                type(exc).__name__,
                elapsed,
            )
            raise

        elapsed = time.perf_counter() - started_at

        logger.info(
            "Model çağrısı başarılı: assistant_id=%s sure_s=%.3f",
            self.assistant_id,
            elapsed,
        )

        return result

    def _ask_once(self, question: str) -> dict[str, Any]:
        if not question.strip():
            raise ModelClientError("Soru boş olamaz.")

        try:
            response = httpx.post(
                f"{self.base_url}/newChat/{self.assistant_id}/{self.token}",
                headers={"User-Agent": "Terazi-Staj/0.1"},
                json={"message": question},
                timeout=60.0,
                follow_redirects=False,
            )
        except httpx.TimeoutException:
            raise ModelClientError(
                "Model isteği zaman aşımına uğradı; "
                "sunucuda işlenip işlenmediği bilinmiyor."
            ) from None
        except httpx.RequestError:
            raise ModelClientError("Model servisiyle iletişim kurulamadı.") from None

        if response.status_code == 429:
            raise RateLimitError(
                retry_after=response.headers.get("Retry-After"),
            )

        if not response.is_success:
            raise ModelClientError(
                f"Model servisi HTTP {response.status_code} döndürdü."
            )

        try:
            data = response.json()
        except ValueError:
            raise ModelClientError("Model servisi geçerli JSON döndürmedi.") from None

        if not isinstance(data, dict) or data.get("status") is not True:
            raise ModelClientError(
                "Model servisi başarılı bir işlem sonucu döndürmedi."
            )

        if not isinstance(data.get("message"), str):
            raise ModelClientError("Yanıtta cevap metni bulunamadı.")

        if not isinstance(data.get("chat_id"), str):
            raise ModelClientError("Yanıtta sohbet kimliği bulunamadı.")

        return data

    def get_credit(self) -> dict[str, Any]:
        max_attempts = 3

        for attempt in range(max_attempts):
            try:
                response = httpx.get(
                    f"{self.base_url}/credit/{self.token}",
                    headers={"User-Agent": "Terazi-Staj/0.1"},
                    timeout=20.0,
                    follow_redirects=False,
                )
            except httpx.RequestError:
                if attempt == max_attempts - 1:
                    raise ModelClientError(
                        "Bakiye sorgusuna 3 denemede ulaşılamadı."
                    ) from None
            else:
                if response.status_code == 429:
                    raise RateLimitError(
                        retry_after=response.headers.get("Retry-After"),
                    )

                if response.status_code not in (502, 503, 504):
                    break

                if attempt == max_attempts - 1:
                    raise ModelClientError(
                        "Bakiye servisi geçici hatadan sonra düzelmedi."
                    )

            time.sleep(2**attempt)

        if not response.is_success:
            raise ModelClientError(
                f"Bakiye servisi HTTP {response.status_code} döndürdü."
            )

        try:
            data = response.json()
        except ValueError:
            raise ModelClientError("Bakiye servisi geçerli JSON döndürmedi.") from None

        if not isinstance(data, dict):
            raise ModelClientError("Bakiye yanıtının yapısı geçersiz.")

        return data
