import hashlib
import json
from pathlib import Path


def load_local_model_config(
    config_path: Path,
    project_root: Path,
) -> dict[str, str | int]:
    settings = json.loads(config_path.read_text(encoding="utf-8"))

    if not isinstance(settings, dict):
        raise TypeError("Yerel model yapılandırması bir JSON nesnesi olmalı.")

    text_fields = (
        "provider",
        "model_identifier",
        "model_repository",
        "model_revision",
        "model_file",
        "model_sha256",
        "quantization",
        "runtime_version",
        "chat_template_file",
        "chat_template_source_revision",
        "chat_template_sha256",
    )

    for name in text_fields:
        value = settings.get(name)

        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Yapılandırma alanı eksik veya geçersiz: {name}.")

    if settings["provider"] != "llama_cpp":
        raise ValueError("Yerel yapılandırmanın sağlayıcısı llama_cpp olmalı.")

    for name, minimum in (("context_size", 1), ("gpu_layers", 0)):
        value = settings.get(name)

        if type(value) is not int or value < minimum:
            raise ValueError(f"Yapılandırma alanı geçersiz: {name}.")

    for name in ("model_sha256", "chat_template_sha256"):
        value = settings[name].lower()

        if len(value) != 64 or any(
            character not in "0123456789abcdef" for character in value
        ):
            raise ValueError(f"SHA-256 biçimi geçersiz: {name}.")

    root = project_root.resolve()
    template_path = (root / settings["chat_template_file"]).resolve()

    if not template_path.is_relative_to(root):
        raise ValueError("Şablon dosyası proje klasörü içinde olmalı.")

    actual_hash = hashlib.sha256(template_path.read_bytes()).hexdigest()

    if actual_hash != settings["chat_template_sha256"].lower():
        raise ValueError("Şablon SHA-256 değeri dosyayla eşleşmiyor.")

    return settings
