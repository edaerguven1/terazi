from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Model, Question, Run
from prompts import build_reading_prompt

DEFAULT_RUN_SETTINGS = {
    "prompt_version": "reading-v1",
    "parser_rule": "single-letter-v1",
    "bootstrap_repetitions": 2000,
    "bootstrap_seed": 42,
}


class RunConfigurationError(ValueError):
    """Koşunun çalıştırma bilgileri geçersiz."""


def validate_run_configuration(
    db: Session,
    run: Run,
    assistant_id: int | None = None,
) -> list[int]:
    if run.settings is not None:
        if not isinstance(run.settings, dict):
            raise RunConfigurationError("Koşunun yöntem ayarları geçersiz.")

        for name in ("prompt_version", "parser_rule"):
            if run.settings.get(name) != DEFAULT_RUN_SETTINGS[name]:
                raise RunConfigurationError(f"Desteklenmeyen yöntem ayarı: {name}.")
    model = db.get(Model, run.model_id)

    if (
        model is None
        or model.provider != "aigency"
        or model.assistant_id is None
        or model.assistant_id <= 0
    ):
        raise RunConfigurationError("Modelin AIGENCY bağlantı bilgileri geçersiz.")

    if assistant_id is not None and model.assistant_id != assistant_id:
        raise RunConfigurationError("Koşunun modeli istemciyle eşleşmiyor.")

    questions = db.scalars(
        select(Question)
        .where(Question.benchmark_id == run.benchmark_id)
        .order_by(Question.id)
    ).all()

    if not questions:
        raise RunConfigurationError("Kıyaslama setinde soru yok.")

    for question in questions:
        if question.passage is None or question.choices is None:
            raise RunConfigurationError(
                "Koşudaki sorunun metni veya seçenekleri eksik."
            )

        if not isinstance(question.choices, list) or any(
            not isinstance(choice, str) for choice in question.choices
        ):
            raise RunConfigurationError("Soru seçenekleri metin listesi olmalı.")

        try:
            build_reading_prompt(
                question.passage,
                question.question_text,
                question.choices,
            )
        except ValueError as exc:
            raise RunConfigurationError(str(exc)) from exc

        if question.expected_answer not in ("A", "B", "C", "D"):
            raise RunConfigurationError("Koşudaki sorunun doğru seçeneği geçersiz.")

    return [question.id for question in questions]
