import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

from logging_config import configure_logging


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    load_dotenv(project_root / ".env")
    configure_logging()

    api_key = os.environ.get("EVREN_API_KEY", "").strip()
    base_url = os.environ.get("EVREN_BASE_URL", "").strip().rstrip("/")
    model_identifier = os.environ.get("EVREN_MODEL_IDENTIFIER", "").strip()

    if not all((api_key, base_url, model_identifier)):
        print("EVREN_API_KEY, EVREN_BASE_URL ve EVREN_MODEL_IDENTIFIER tanımlanmalı.")
        return

    started_at = time.perf_counter()

    try:
        response = httpx.post(
            f"{base_url}/chat/completions",
            headers={"X-API-Key": api_key, "User-Agent": "Terazi-Staj/0.1"},
            json={
                "model": model_identifier,
                "messages": [
                    {
                        "role": "user",
                        "content": (
                            "Türkiye'nin başkenti neresidir? Yalnızca şehir adını yaz."
                        ),
                    }
                ],
                "temperature": 0,
                "thinking": False,
                "max_tokens": 128,
                "stream": False,
            },
            timeout=60.0,
            follow_redirects=False,
        )
    except httpx.RequestError:
        print("İstek tamamlanamadı; sunucuda işlenip işlenmediği bilinmiyor.")
        print("Otomatik yeniden deneme yapılmadı.")
        return

    print("HTTP durum kodu:", response.status_code)
    print("Süre:", round(time.perf_counter() - started_at, 2), "saniye")

    if not response.is_success:
        print("Model isteği başarısız oldu; otomatik yeniden deneme yapılmadı.")
        return

    try:
        data = response.json()
    except ValueError:
        print("EVREN geçerli JSON döndürmedi.")
        return

    if not isinstance(data, dict):
        print("EVREN yanıtı bir JSON nesnesi olmalı.")
        return

    choices = data.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        print("Yanıtta beklenen choices alanı bulunamadı.")
        return

    choice = choices[0]
    message = choice.get("message")
    if not isinstance(message, dict) or not isinstance(message.get("content"), str):
        print("Yanıtta cevap metni bulunamadı.")
        return

    print("Dönen model kimliği:", data.get("model"))
    print("Ham cevap:", repr(message["content"]))
    print("Bitiş nedeni:", choice.get("finish_reason"))
    print("Token kullanımı:", data.get("usage"))

    if choice.get("finish_reason") != "stop":
        print("Yanıt normal şekilde tamamlanmadı; başarılı cevap sayılmamalı.")

    print("Bu tek soru bağlantı denemesidir; veritabanına kayıt yapılmadı.")


if __name__ == "__main__":
    main()
