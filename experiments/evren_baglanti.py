import os
from pathlib import Path
from urllib.parse import quote

import httpx
from dotenv import load_dotenv

from logging_config import configure_logging


def get_json(client: httpx.Client, path: str) -> dict:
    try:
        response = client.get(path)
    except httpx.RequestError:
        raise RuntimeError(
            "EVREN'e ulaşılamadı veya istek zaman aşımına uğradı."
        ) from None

    if not response.is_success:
        raise RuntimeError(f"EVREN HTTP {response.status_code} döndürdü.")

    try:
        data = response.json()
    except ValueError:
        raise RuntimeError("EVREN geçerli JSON döndürmedi.") from None

    if not isinstance(data, dict):
        raise TypeError("EVREN yanıtı bir JSON nesnesi olmalı.")

    return data


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    load_dotenv(project_root / ".env")
    configure_logging()

    token = os.environ.get("EVREN_API_KEY", "").strip()
    base_url = os.environ.get("EVREN_BASE_URL", "").strip().rstrip("/")
    model_identifier = os.environ.get("EVREN_MODEL_IDENTIFIER", "").strip()

    if not all((token, base_url, model_identifier)):
        print("EVREN_API_KEY, EVREN_BASE_URL ve EVREN_MODEL_IDENTIFIER tanımlanmalı.")
        return

    try:
        with httpx.Client(
            base_url=f"{base_url}/",
            headers={"X-API-Key": token, "User-Agent": "Terazi-Staj/0.1"},
            timeout=20.0,
            follow_redirects=False,
        ) as client:
            terms = get_json(client, "terms/status")
            print("Kullanım şartları sürümü:", terms.get("current_version"))
            print("Kullanım şartları kabul edilmiş:", terms.get("accepted"))

            model = get_json(client, f"models/{quote(model_identifier, safe='')}")
            print("Model kimliği:", model.get("id"))
            print("Bağlam uzunluğu:", model.get("context_length"))
            print(
                "Varsayılan çıktı token sınırı:", model.get("default_max_output_tokens")
            )
            print("Hassasiyet:", model.get("precision"))
            print("Desteklenen yetenekler:", model.get("capabilities"))

            if terms.get("accepted") is not True:
                print(
                    "Soru göndermeden önce kullanım şartlarını siteden okuyup onaylayın."
                )
    except (RuntimeError, TypeError) as exc:
        print(str(exc))

    print("Model çağrısı yapılmadı; yalnızca bağlantı bilgileri sorgulandı.")


if __name__ == "__main__":
    main()
