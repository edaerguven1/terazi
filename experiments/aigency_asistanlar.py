import os

import httpx
from dotenv import load_dotenv

from logging_config import configure_logging

load_dotenv()
configure_logging()

base_url = os.environ["AIGENCY_BASE_URL"].rstrip("/")
token = os.environ["AIGENCY_API_TOKEN"]

try:
    response = httpx.get(
        f"{base_url}/ai-team-list/{token}",
        headers={"User-Agent": "Terazi-Staj/0.1"},
        timeout=20.0,
        follow_redirects=False,
    )
except httpx.RequestError:
    print("Asistan listesine ulaşılamadı.")
else:
    print("HTTP durum kodu:", response.status_code)

    if response.status_code == 200:
        try:
            assistants = response.json()
        except ValueError:
            print("Sunucu geçerli JSON döndürmedi.")
        else:
            if isinstance(assistants, list):
                for assistant in assistants:
                    print(
                        "ID:",
                        assistant.get("id"),
                        "| Ad:",
                        assistant.get("name"),
                    )
            else:
                print("Yanıt beklenen liste biçiminde değil.")
    else:
        print("Asistan listesi alınamadı.")
