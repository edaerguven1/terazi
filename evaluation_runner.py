import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from evaluation_service import ask_and_save_answer
from evren_client import EvrenClient
from local_model_client import LocalModelClient
from model_client import AigencyClient, ModelClientError
from models import Answer, Model, Run
from run_validation import (
    RunConfigurationError,
    bind_run_snapshot,
    get_default_run_settings,
    validate_run_configuration,
)
from scoring_service import score_saved_answer

logger = logging.getLogger(__name__)


def evaluate_question(
    session_factory: sessionmaker[Session],
    client: AigencyClient | LocalModelClient | EvrenClient,
    run_id: int,
    question_id: int,
) -> int:
    answer_id = ask_and_save_answer(
        session_factory=session_factory,
        client=client,
        run_id=run_id,
        question_id=question_id,
    )

    with session_factory.begin() as db:
        score_saved_answer(db, answer_id)

    return answer_id


def evaluate_run(
    session_factory: sessionmaker[Session],
    client: AigencyClient | LocalModelClient | EvrenClient,
    run_id: int | None = None,
) -> list[int]:
    validation_error: ValueError | None = None

    with session_factory.begin() as db:
        if run_id is None:
            if isinstance(client, (LocalModelClient, EvrenClient)):
                run = select_queued_run(
                    db,
                    model_identifier=client.model_identifier,
                    provider="evren"
                    if isinstance(client, EvrenClient)
                    else "llama_cpp",
                )
            else:
                run = select_queued_run(
                    db,
                    assistant_id=client.assistant_id,
                )

            if run is None:
                return []
        else:
            run = db.get(Run, run_id, with_for_update=True)

            if run is None:
                raise ValueError("Koşu bulunamadı.")

            if run.status not in ("pending", "failed"):
                raise ValueError("Koşu başlatılmaya uygun değil.")

        run_id = run.id

        try:
            if isinstance(client, (LocalModelClient, EvrenClient)):
                question_ids = validate_run_configuration(
                    db,
                    run,
                    model_identifier=client.model_identifier,
                    provider="evren"
                    if isinstance(client, EvrenClient)
                    else "llama_cpp",
                )
            else:
                question_ids = validate_run_configuration(
                    db,
                    run,
                    assistant_id=client.assistant_id,
                )

            if run.settings is None:
                existing_answer_id = db.scalar(
                    select(Answer.id).where(Answer.run_id == run.id).limit(1)
                )

                if existing_answer_id is not None:
                    raise RunConfigurationError(
                        "Kayıtlı cevapların yöntem bilgisi eksik."
                    )

                settings = get_default_run_settings(db, run)

                if isinstance(client, LocalModelClient):
                    if not client.runtime_settings:
                        raise RunConfigurationError(
                            "Yerel modelin çalışma bilgileri eksik."
                        )

                    for name, value in client.runtime_settings.items():
                        if name in settings and settings[name] != value:
                            raise RunConfigurationError(
                                f"Yerel çalışma bilgisi yöntem ayarıyla çelişiyor: {name}."
                            )

                    settings.update(client.runtime_settings)

                run.settings = settings

            elif isinstance(client, LocalModelClient):
                if not client.runtime_settings:
                    raise RunConfigurationError(
                        "Yerel modelin çalışma bilgileri eksik."
                    )

                can_initialize_runtime = run.started_at is None and all(
                    name not in run.settings for name in client.runtime_settings
                )

                if can_initialize_runtime:
                    existing_answer_id = db.scalar(
                        select(Answer.id).where(Answer.run_id == run.id).limit(1)
                    )
                    if existing_answer_id is not None:
                        raise RunConfigurationError(
                            "Kayıtlı cevapların yerel çalışma bilgileri eksik."
                        )

                    run.settings = dict(run.settings) | client.runtime_settings
                else:
                    for name, value in client.runtime_settings.items():
                        if run.settings.get(name) != value:
                            raise RunConfigurationError(
                                f"Kayıtlı yerel çalışma ayarı değişmiş: {name}."
                            )

            bind_run_snapshot(db, run)

        except RunConfigurationError as exc:
            run.status = "failed"
            run.finished_at = datetime.now(UTC)
            run.error_message = str(exc)
            validation_error = exc
        else:
            run.status = "running"
            run.error_message = None

            if run.started_at is None:
                run.started_at = datetime.now(UTC)

            run.finished_at = None

    if validation_error is not None:
        raise validation_error

    answer_ids = []

    try:
        for question_id in question_ids:
            with session_factory() as db:
                existing_id = db.scalar(
                    select(Answer.id).where(
                        Answer.run_id == run_id,
                        Answer.question_id == question_id,
                    )
                )

            if existing_id is None:
                answer_id = evaluate_question(
                    session_factory,
                    client,
                    run_id,
                    question_id,
                )
            else:
                with session_factory.begin() as db:
                    score_saved_answer(db, existing_id)

                answer_id = existing_id

            answer_ids.append(answer_id)

        with session_factory.begin() as db:
            run = db.get(Run, run_id)
            run.status = "completed"
            run.finished_at = datetime.now(UTC)

    except (Exception, KeyboardInterrupt) as exc:
        try:
            with session_factory.begin() as db:
                run = db.get(Run, run_id)
                run.status = "failed"
                run.finished_at = datetime.now(UTC)
                run.error_message = (
                    str(exc) if isinstance(exc, ModelClientError) else None
                )
        except SQLAlchemyError:
            logger.error(
                "Koşunun hata durumu kaydedilemedi: run_id=%s",
                run_id,
            )
        raise

    return answer_ids


def select_queued_run(
    db: Session,
    assistant_id: int | None = None,
    model_identifier: str | None = None,
    provider: str | None = None,
) -> Run | None:
    if (assistant_id is None) == (model_identifier is None):
        raise ValueError("Kuyruk seçimi için tek bir model kimliği gerekli.")

    expected_provider = provider or (
        "llama_cpp" if model_identifier is not None else "aigency"
    )
    if expected_provider not in ("aigency", "llama_cpp", "evren") or (
        expected_provider == "aigency"
    ) != (assistant_id is not None):
        raise ValueError("Kuyruk sağlayıcısı ile model kimliği uyumsuz.")

    statement = (
        select(Run).join(Model, Run.model_id == Model.id).where(Run.status == "queued")
    )

    if model_identifier is not None:
        statement = statement.where(
            Model.provider == expected_provider,
            Model.model_identifier == model_identifier,
        )
    else:
        statement = statement.where(
            Model.provider == "aigency",
            Model.assistant_id == assistant_id,
        )

    statement = (
        statement.order_by(Run.id).limit(1).with_for_update(of=Run, skip_locked=True)
    )

    return db.scalar(statement)
