import logging

from logging_config import SecretRedactingFormatter


def test_formatter_masks_configured_token(monkeypatch):
    token = "ornek-test-anahtari"
    monkeypatch.setenv("AIGENCY_API_TOKEN", token)

    record = logging.makeLogRecord(
        {
            "msg": "İstek adresi: %s",
            "args": (f"https://example.invalid/api/{token}",),
        }
    )

    output = SecretRedactingFormatter("%(message)s").format(record)

    assert token not in output
    assert "[GİZLİ]" in output


def test_formatter_masks_token_inside_traceback(monkeypatch):
    token = "ornek-test-anahtari"
    monkeypatch.setenv("AIGENCY_API_TOKEN", token)

    try:
        raise RuntimeError(f"Bağlantı başarısız: {token}")
    except RuntimeError as exc:
        record = logging.makeLogRecord(
            {
                "msg": "İstek tamamlanamadı.",
                "exc_info": (type(exc), exc, exc.__traceback__),
            }
        )

    output = SecretRedactingFormatter("%(message)s").format(record)

    assert "RuntimeError" in output
    assert token not in output
    assert "[GİZLİ]" in output


def test_formatter_masks_token_pattern_without_env(monkeypatch):
    monkeypatch.delenv("AIGENCY_API_TOKEN", raising=False)

    token = "aigency_ornek123"
    record = logging.makeLogRecord({"msg": f"İstek adresindeki anahtar: {token}"})

    output = SecretRedactingFormatter("%(message)s").format(record)

    assert token not in output
    assert "[GİZLİ]" in output
