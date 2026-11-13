import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from evren_client import EVREN_GENERATION_SETTINGS, EvrenClient
from local_model_client import LOCAL_GENERATION_SETTINGS, LocalModelClient
from model_client import AigencyClient
from models import Answer, Model, Question, QuestionExecution, Run
from question_prompts import build_question_prompt
from run_validation import validate_model_connection

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PreparedQuestion:
    execution_id: int
    run_id: int
    question_id: int
    question_text: str
    choice_labels: str | None = None
    max_tokens: int | None = None


def validate_run_question(
    db: Session,
    run_id: int,
    question_id: int,
) -> tuple[Run, Question]:
    run = db.get(Run, run_id)

    if run is None:
        raise ValueError("Değerlendirme koşusu bulunamadı.")

    question = db.get(Question, question_id)

    if question is None:
        raise ValueError("Soru bulunamadı.")

    if question.benchmark_id != run.benchmark_id:
        raise ValueError("Soru, koşunun kıyaslama setine ait değil.")

    return run, question


def claim_question_execution(
    db: Session,
    run_id: int,
    question_id: int,
) -> int:
    run, question = validate_run_question(db, run_id, question_id)

    existing_answer = db.scalar(
        select(Answer).where(
            Answer.run_id == run.id,
            Answer.question_id == question.id,
        )
    )

    if existing_answer is not None:
        raise ValueError("Bu koşuda soru zaten cevaplanmış.")

    statement = (
        insert(QuestionExecution)
        .values(
            run_id=run.id,
            question_id=question.id,
            status="processing",
        )
        .on_conflict_do_nothing(constraint="uq_question_executions_run_question")
        .returning(QuestionExecution.id)
    )

    execution_id = db.scalar(statement)

    if execution_id is None:
        raise ValueError("Bu soru için işleme kaydı zaten mevcut.")

    return execution_id


def ask_and_save_answer(
    session_factory: sessionmaker[Session],
    client: AigencyClient | LocalModelClient | EvrenClient,
    run_id: int,
    question_id: int,
) -> int:
    """Soruyu bir kez sahiplenir; HTTP çağrısı boyunca DB oturumu tutmaz."""
    if isinstance(client, (LocalModelClient, EvrenClient)):
        prepared = prepare_question_execution(
            session_factory=session_factory,
            run_id=run_id,
            question_id=question_id,
            model_identifier=client.model_identifier,
            provider="evren" if isinstance(client, EvrenClient) else "llama_cpp",
        )
    else:
        prepared = prepare_question_execution(
            session_factory=session_factory,
            run_id=run_id,
            question_id=question_id,
            assistant_id=client.assistant_id,
        )
    try:
        started_at = time.perf_counter()
        request_options = {}
        if isinstance(client, (LocalModelClient, EvrenClient)):
            defaults = (
                EVREN_GENERATION_SETTINGS
                if isinstance(client, EvrenClient)
                else LOCAL_GENERATION_SETTINGS
            )
            if (
                prepared.max_tokens is not None
                and prepared.max_tokens != defaults["max_tokens"]
            ):
                request_options["max_tokens"] = prepared.max_tokens
        if isinstance(client, LocalModelClient) and prepared.choice_labels is not None:
            request_options["labels"] = prepared.choice_labels
        result = client.ask(prepared.question_text, **request_options)
        latency_seconds = time.perf_counter() - started_at
        return save_execution_answer(
            session_factory,
            prepared,
            result["message"],
            latency_seconds=latency_seconds,
            usage=result.get("usage")
            if isinstance(result.get("usage"), dict)
            else None,
            finish_reason=result.get("finish_reason")
            if isinstance(result.get("finish_reason"), str)
            else None,
        )
    except (Exception, KeyboardInterrupt):
        # Çağrı yapılmış olabilir; otomatik tekrar göndermiyoruz.
        try:
            mark_execution_uncertain(
                session_factory,
                prepared.execution_id,
            )
        except SQLAlchemyError:
            logger.error(
                "İşlem durumu kaydedilemedi; otomatik tekrar yasak: execution_id=%s",
                prepared.execution_id,
            )
        raise


def mark_execution_uncertain(
    session_factory: sessionmaker[Session],
    execution_id: int,
) -> None:
    with session_factory.begin() as db:
        execution = db.get(QuestionExecution, execution_id, with_for_update=True)
        if execution is not None and execution.status == "processing":
            execution.status = "uncertain"
            execution.finished_at = datetime.now(UTC)

    logger.warning(
        "İşlem sonucu belirsiz; otomatik tekrar yasak: execution_id=%s",
        execution_id,
    )


def prepare_question_execution(
    session_factory: sessionmaker[Session],
    run_id: int,
    question_id: int,
    assistant_id: int | None = None,
    model_identifier: str | None = None,
    provider: str | None = None,
) -> PreparedQuestion:
    with session_factory.begin() as db:
        run, question = validate_run_question(db, run_id, question_id)
        model = db.get(Model, run.model_id)

        validate_model_connection(
            model,
            assistant_id=assistant_id,
            model_identifier=model_identifier,
            provider=provider,
        )

        method = (run.settings or {}).get("generation_method", "free-text-v1")
        choice_labels = None

        if method == "grammar-choice-v1":
            if model.provider != "llama_cpp":
                raise ValueError("Bu sağlayıcı gramerli üretimi desteklemiyor.")

            if question.choices is None or not 3 <= len(question.choices) <= 5:
                raise ValueError("Gramerli üretim üç ile beş seçenek gerektiriyor.")

            choice_labels = "ABCDE"[: len(question.choices)]

        elif method != "free-text-v1":
            raise ValueError("Üretim yöntemi desteklenmiyor.")

        max_tokens = (
            (run.settings or {}).get("max_tokens")
            if model.provider in ("llama_cpp", "evren")
            else None
        )
        if max_tokens is not None and (type(max_tokens) is not int or max_tokens <= 0):
            raise ValueError("Çıktı token sınırı pozitif bir tamsayı olmalı.")

        prompt = build_question_prompt(question)

        execution_id = claim_question_execution(
            db,
            run_id,
            question_id,
        )

        prepared = PreparedQuestion(
            execution_id=execution_id,
            run_id=run_id,
            question_id=question_id,
            question_text=prompt,
            choice_labels=choice_labels,
            max_tokens=max_tokens,
        )

    return prepared


def save_execution_answer(
    session_factory: sessionmaker[Session],
    prepared: PreparedQuestion,
    response_text: str,
    *,
    latency_seconds: float | None = None,
    usage: dict | None = None,
    finish_reason: str | None = None,
) -> int:
    if not response_text.strip():
        raise ValueError("Model cevabı boş olamaz.")
    if finish_reason not in (None, "stop", "length"):
        raise ValueError("Cevap bitiş nedeni desteklenmiyor.")

    with session_factory.begin() as db:
        execution = db.get(
            QuestionExecution,
            prepared.execution_id,
            with_for_update=True,
        )

        if execution is None:
            raise ValueError("İşleme kaydı bulunamadı.")

        if (
            execution.run_id != prepared.run_id
            or execution.question_id != prepared.question_id
        ):
            raise ValueError("İşleme kaydı soru ve koşuyla eşleşmiyor.")

        if execution.status != "processing":
            raise ValueError("İşleme kaydı cevap kaydetmeye uygun değil.")

        answer = Answer(
            run_id=prepared.run_id,
            question_id=prepared.question_id,
            response_text=response_text,
            latency_seconds=latency_seconds,
            usage=usage,
            finish_reason=finish_reason,
        )
        db.add(answer)
        db.flush()

        answer_id = answer.id
        execution.status = "completed"
        execution.finished_at = datetime.now(UTC)

    logger.info(
        "Cevap kaydedildi: answer_id=%s run_id=%s question_id=%s",
        answer_id,
        prepared.run_id,
        prepared.question_id,
    )

    return answer_id
