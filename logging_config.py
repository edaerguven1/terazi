import logging
import os
import re


class SecretRedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)

        token = os.environ.get("AIGENCY_API_TOKEN")

        if token:
            message = message.replace(token, "[GİZLİ]")

        return re.sub(
            r"aigency_[A-Za-z0-9_-]+",
            "[GİZLİ]",
            message,
        )


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO)

    root = logging.getLogger()
    root.setLevel(logging.INFO)

    formatter = SecretRedactingFormatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    for handler in root.handlers:
        handler.setFormatter(formatter)

    for name in ("httpx", "httpcore", "httpx2", "httpcore2"):
        logging.getLogger(name).setLevel(logging.WARNING)
