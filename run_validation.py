from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Model, Question, Run
from question_prompts import build_question_prompt

DEFAULT_RUN_SETTINGS = {
    "prompt_version": "reading-v1",
    "parser_rule": "single-letter-v1",
    "bootstrap_repetitions": 2000,
    "bootstrap_seed": 42,
}

MORPHOLOGY_RUN_SETTINGS = {
    "prompt_version": "morphology-choice-v1",
    "parser_rule": "single-letter-v1",
    "bootstrap_repetitions": 2000,
    "bootstrap_seed": 42,
    "bootstrap_grouping": "stem",
}


class RunConfigurationError(ValueError):
    """Koşunun çalıştırma bilgileri geçersiz."""


def get_default_run_settings(
    db: Session,
    run: Run,
) -> dict[str, str | int]:
    question_types = set(
        db.scalars(
            select(Question.task_type)
            .where(Question.benchmark_id == run.benchmark_id)
            .distinct()
        ).all()
    )

    if not question_types:
        raise RunConfigurationError("Kıyaslama setinde soru yok.")

    if question_types == {"reading"}:
        return dict(DEFAULT_RUN_SETTINGS)

    if question_types == {"morphology"}:
        return dict(MORPHOLOGY_RUN_SETTINGS)

    raise RunConfigurationError("Koşuda desteklenmeyen veya karışık soru türleri var.")


def validate_run_configuration(
    db: Session,
    run: Run,
    assistant_id: int | None = None,
) -> list[int]:
    if run.settings is not None and not isinstance(run.settings, dict):
        raise RunConfigurationError("Koşunun yöntem ayarları geçersiz.")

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

    expected_settings = get_default_run_settings(db, run)

    if run.settings is not None:
        for name, value in expected_settings.items():
            if name in ("bootstrap_repetitions", "bootstrap_seed"):
                continue

            if run.settings.get(name) != value:
                raise RunConfigurationError(f"Desteklenmeyen yöntem ayarı: {name}.")

    for question in questions:
        if question.task_type == "reading" and (
            question.passage is None or question.choices is None
        ):
            raise RunConfigurationError(
                "Koşudaki sorunun metni veya seçenekleri eksik."
            )

        if not isinstance(question.choices, list) or any(
            not isinstance(choice, str) for choice in question.choices
        ):
            raise RunConfigurationError("Soru seçenekleri metin listesi olmalı.")

        try:
            build_question_prompt(question)
        except ValueError as exc:
            raise RunConfigurationError(str(exc)) from exc

        labels = "ABCDE"[: len(question.choices)]

        if question.expected_answer not in tuple(labels):
            raise RunConfigurationError("Koşudaki sorunun doğru seçeneği geçersiz.")

    return [question.id for question in questions]
