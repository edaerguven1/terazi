import argparse
import os
import time
from pathlib import Path

from database import SessionLocal
from evaluation_runner import evaluate_run
from evren_client import EvrenClient
from local_model_client import LocalModelClient
from local_model_config import load_local_model_config
from logging_config import configure_logging
from model_client import AigencyClient
from run_validation import RunConfigurationError


def required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value or value == "CHANGE_ME":
        raise ValueError(f"Worker için {name} tanımlanmalı.")
    return value


def main(
    watch: bool = False,
    provider: str = "aigency",
) -> None:
    configure_logging()

    if provider == "llama_cpp":
        project_root = Path(__file__).resolve().parent
        runtime_settings = load_local_model_config(
            project_root / "config" / "yerel_erk.json",
            project_root=project_root,
        )
        model_identifier = required_env("LOCAL_MODEL_IDENTIFIER")

        if runtime_settings["model_identifier"] != model_identifier:
            raise ValueError("Yerel model kimliği yapılandırmayla eşleşmiyor.")

        client = LocalModelClient(
            base_url=required_env("LOCAL_MODEL_BASE_URL"),
            model_identifier=model_identifier,
            runtime_settings=runtime_settings,
        )
    elif provider == "evren":
        client = EvrenClient(
            base_url=required_env("EVREN_BASE_URL"),
            api_key=required_env("EVREN_API_KEY"),
            model_identifier=required_env("EVREN_MODEL_IDENTIFIER"),
        )
    elif provider == "aigency":
        client = AigencyClient(
            base_url=required_env("AIGENCY_BASE_URL"),
            token=required_env("AIGENCY_API_TOKEN"),
            assistant_id=int(required_env("AIGENCY_ASSISTANT_ID")),
        )
    else:
        raise ValueError("Desteklenmeyen model sağlayıcısı.")

    if watch:
        print("Kuyruk dinleniyor. İş yokken 2 saniye beklenecek.")

    while True:
        try:
            answer_ids = evaluate_run(
                session_factory=SessionLocal,
                client=client,
            )
        except RunConfigurationError as exc:
            if not watch:
                raise

            print(f"Geçersiz koşu atlandı: {exc}", flush=True)
            continue

        if answer_ids:
            print("Koşu tamamlandı.")
            print("İşlenen cevap sayısı:", len(answer_ids))
        elif not watch:
            print("Bu asistan için kuyrukta uygun iş yok.")

        if not watch:
            return

        if not answer_ids:
            time.sleep(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch", action="store_true")
    parser.add_argument(
        "--provider",
        choices=["aigency", "llama_cpp", "evren"],
        default="aigency",
    )
    args = parser.parse_args()

    main(
        watch=args.watch,
        provider=args.provider,
    )
