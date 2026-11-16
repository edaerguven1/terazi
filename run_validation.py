from sqlalchemy import select
from sqlalchemy.orm import Session

from benchmark_snapshot import SNAPSHOT_FIELDS, snapshot_questions
from evren_client import EVREN_GENERATION_SETTINGS
from local_model_client import LOCAL_GENERATION_SETTINGS
from models import Answer, Model, Question, Run
from question_prompts import build_question_prompt

RESPONSE_COMPLETION_RULE = "accept-nonempty-length-v1"

DEFAULT_RUN_SETTINGS = {
    "prompt_version": "reading-v1",
    "parser_rule": "leading-choice-v2",
    "response_completion_rule": RESPONSE_COMPLETION_RULE,
    "bootstrap_repetitions": 2000,
    "bootstrap_seed": 42,
}

MORPHOLOGY_RUN_SETTINGS = {
    "prompt_version": "morphology-choice-v1",
    "parser_rule": "leading-choice-v2",
    "response_completion_rule": RESPONSE_COMPLETION_RULE,
    "bootstrap_repetitions": 2000,
    "bootstrap_seed": 42,
    "bootstrap_grouping": "stem",
}

MORPHOLOGY_MAX_TOKENS = 256
SUPPORTED_PARSER_RULES = frozenset({"single-letter-v1", "leading-choice-v2"})


class RunConfigurationError(ValueError):
    """Koşunun çalıştırma bilgileri geçersiz."""


def bind_run_snapshot(db: Session, run: Run) -> None:
    questions = db.scalars(
        select(Question)
        .where(Question.benchmark_id == run.benchmark_id)
        .order_by(Question.id)
    ).all()
    try:
        snapshot = snapshot_questions(questions)
    except ValueError as exc:
        raise RunConfigurationError(str(exc)) from exc

    settings = dict(run.settings or {})
    if any(name in settings for name in SNAPSHOT_FIELDS):
        for name, value in snapshot.items():
            if settings.get(name) != value:
                raise RunConfigurationError(
                    f"Koşunun veri veya istem özeti değişmiş: {name}."
                )
        return

    has_answer = (
        run.id is not None
        and db.scalar(select(Answer.id).where(Answer.run_id == run.id).limit(1))
        is not None
    )
    if run.started_at is not None or has_answer:
        raise RunConfigurationError(
            "Başlamış koşunun kaynak ve istem hash bilgileri eksik."
        )

    run.settings = settings | snapshot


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
        settings = dict(DEFAULT_RUN_SETTINGS)
    elif question_types == {"morphology"}:
        settings = dict(MORPHOLOGY_RUN_SETTINGS)
    else:
        raise RunConfigurationError(
            "Koşuda desteklenmeyen veya karışık soru türleri var."
        )

    model = db.get(Model, run.model_id)

    if model is not None and model.provider == "llama_cpp":
        settings.update(LOCAL_GENERATION_SETTINGS)
    elif model is not None and model.provider == "evren":
        settings.update(EVREN_GENERATION_SETTINGS)
        settings.update(provider="evren", model_identifier=model.model_identifier)

    if (
        question_types == {"morphology"}
        and model is not None
        and model.provider in ("llama_cpp", "evren")
    ):
        settings["max_tokens"] = MORPHOLOGY_MAX_TOKENS

    return settings


def validate_model_connection(
    model: Model | None,
    assistant_id: int | None = None,
    model_identifier: str | None = None,
    provider: str | None = None,
) -> None:
    if model is None:
        raise RunConfigurationError("Koşunun model kaydı bulunamadı.")

    expected_provider = provider
    if expected_provider is None and model_identifier is not None:
        expected_provider = "llama_cpp"
    elif expected_provider is None and assistant_id is not None:
        expected_provider = "aigency"

    if expected_provider is not None and model.provider != expected_provider:
        raise RunConfigurationError("Koşunun modeli istemciyle eşleşmiyor.")

    if model.provider == "aigency":
        if model.assistant_id is None or model.assistant_id <= 0:
            raise RunConfigurationError("Modelin AIGENCY bağlantı bilgileri geçersiz.")

        if assistant_id is not None and model.assistant_id != assistant_id:
            raise RunConfigurationError("Koşunun modeli istemciyle eşleşmiyor.")

        if model_identifier is not None:
            raise RunConfigurationError("Koşunun modeli istemciyle eşleşmiyor.")

    elif model.provider in ("llama_cpp", "evren"):
        if (
            not isinstance(model.model_identifier, str)
            or not model.model_identifier.strip()
            or model.assistant_id is not None
        ):
            if model.provider == "evren":
                raise RunConfigurationError(
                    "Modelin EVREN bağlantı bilgileri geçersiz."
                )
            raise RunConfigurationError("Yerel modelin bağlantı bilgileri geçersiz.")

        if (
            model.provider == "evren"
            and model.model_identifier.strip().lower() == "auto"
        ):
            raise RunConfigurationError("EVREN için sabit bir model kimliği gerekli.")

        if assistant_id is not None:
            raise RunConfigurationError("Koşunun modeli istemciyle eşleşmiyor.")

        if model_identifier is not None and model.model_identifier != model_identifier:
            raise RunConfigurationError("Koşunun modeli istemciyle eşleşmiyor.")

    else:
        raise RunConfigurationError("Modelin sağlayıcısı desteklenmiyor.")


def validate_run_configuration(
    db: Session,
    run: Run,
    assistant_id: int | None = None,
    model_identifier: str | None = None,
    provider: str | None = None,
) -> list[int]:
    if run.settings is not None and not isinstance(run.settings, dict):
        raise RunConfigurationError("Koşunun yöntem ayarları geçersiz.")

    model = db.get(Model, run.model_id)

    validate_model_connection(
        model,
        assistant_id=assistant_id,
        model_identifier=model_identifier,
        provider=provider,
    )

    method = run.generation_method
    if method not in ("free-text-v1", "grammar-choice-v1"):
        raise RunConfigurationError("Üretim yöntemi desteklenmiyor.")

    if method == "grammar-choice-v1" and model.provider != "llama_cpp":
        raise RunConfigurationError("Bu sağlayıcı gramerli üretimi desteklemiyor.")

    questions = db.scalars(
        select(Question)
        .where(Question.benchmark_id == run.benchmark_id)
        .order_by(Question.id)
    ).all()

    expected_settings = get_default_run_settings(db, run)

    if run.settings is not None:
        parser_rule = run.settings.get("parser_rule")
        if parser_rule not in SUPPORTED_PARSER_RULES:
            raise RunConfigurationError("Desteklenmeyen yöntem ayarı: parser_rule.")
        # Eski koşular kendi kayıtlı ayrıştırıcısıyla güvenle devam eder;
        # yeni koşular leading-choice-v2 varsayılanını alır.
        expected_settings["parser_rule"] = parser_rule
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

        if method == "grammar-choice-v1" and not 3 <= len(question.choices) <= 5:
            raise RunConfigurationError(
                "Gramerli üretim üç ile beş seçenek gerektiriyor."
            )

        try:
            build_question_prompt(question)
        except ValueError as exc:
            raise RunConfigurationError(str(exc)) from exc

        labels = "ABCDE"[: len(question.choices)]

        if question.expected_answer not in tuple(labels):
            raise RunConfigurationError("Koşudaki sorunun doğru seçeneği geçersiz.")

    if run.settings is not None and any(
        name in run.settings for name in SNAPSHOT_FIELDS
    ):
        snapshot = snapshot_questions(questions)
        for name, value in snapshot.items():
            if run.settings.get(name) != value:
                raise RunConfigurationError(
                    f"Koşunun veri veya istem özeti değişmiş: {name}."
                )

    return [question.id for question in questions]
