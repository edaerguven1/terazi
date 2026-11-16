import os

import httpx
from dotenv import load_dotenv

from logging_config import configure_logging

load_dotenv()

BASE_URL = os.environ["AIGENCY_BASE_URL"].rstrip("/")
TOKEN = os.environ["AIGENCY_API_TOKEN"]
ASSISTANT_ID = int(os.environ["AIGENCY_ASSISTANT_ID"])

HEADERS = {
    "User-Agent": "Terazi-Staj/0.1",
}

QUESTION = "Türkiye'nin başkenti neresidir? Yalnızca şehir adını yaz."


def main() -> None:
    configure_logging()
    try:
        with httpx.Client(
            headers=HEADERS,
            timeout=60.0,
            follow_redirects=False,
        ) as client:
            response = client.post(
                f"{BASE_URL}/newChat/{ASSISTANT_ID}/{TOKEN}",
                json={"message": QUESTION},
            )
    except httpx.RequestError:
        print("Bağlantı hatası veya zaman aşımı oluştu.")
        print("Tekrar göndermeden önce sohbet ve bakiyeyi kontrol et.")
        return

    print("HTTP durum kodu:", response.status_code)

    try:
        data = response.json()
    except ValueError:
        print("Sunucu geçerli JSON döndürmedi.")
        return

    if not isinstance(data, dict):
        print("Sunucu beklenen yanıt yapısını döndürmedi.")
        return

    if response.is_success and data.get("status") is True:
        print("Cevap:", data.get("message"))
        print("Sohbet kimliği:", data.get("chat_id"))
        print("Kalan kredi:", data.get("remaining_credit"))
    else:
        message = str(data.get("message", "Açıklama yok"))
        print("Hata:", message.replace(TOKEN, "[GİZLİ]"))


if __name__ == "__main__":
    main()
