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
        f"{base_url}/credit/{token}",
        headers={"User-Agent": "Terazi-Staj/0.1"},
        timeout=20.0,
        follow_redirects=False,
    )
except httpx.RequestError:
    print("Sunucuya ulaşılamadı veya istek zaman aşımına uğradı.")
else:
    print("HTTP durum kodu:", response.status_code)

    if response.status_code == 200:
        try:
            data = response.json()
        except ValueError:
            print("Sunucu geçerli JSON döndürmedi.")
        else:
            print("Kalan kredi:", data.get("credit"))
            print("Düşük kredi uyarısı:", data.get("low_credit"))
    else:
        print("Bakiye sorgusu başarısız oldu.")
