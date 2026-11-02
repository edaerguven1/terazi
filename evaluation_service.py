import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from model_client import AigencyClient
from models import Answer, Model, Question, QuestionExecution, Run
from prompts import build_reading_prompt

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PreparedQuestion:
    execution_id: int
    run_id: int
    question_id: int
    question_text: str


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
    client: AigencyClient,
    run_id: int,
    question_id: int,
) -> int:
    """Soruyu bir kez sahiplenir; HTTP çağrısı boyunca DB oturumu tutmaz."""
    prepared = prepare_question_execution(
        session_factory,
        run_id,
        question_id,
        client.assistant_id,
    )

    try:
        result = client.ask(prepared.question_text)
        return save_execution_answer(
            session_factory,
            prepared,
            result["message"],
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
    assistant_id: int,
) -> PreparedQuestion:
    with session_factory.begin() as db:
        run, question = validate_run_question(db, run_id, question_id)
        model = db.get(Model, run.model_id)

        if model is None:
            raise ValueError("Koşunun model kaydı bulunamadı.")

        if model.provider != "aigency":
            raise ValueError("Modelin sağlayıcısı AIGENCY değil.")

        if model.assistant_id != assistant_id:
            raise ValueError("Model kaydı ile istemcinin asistan kimliği eşleşmiyor.")

        if question.choices is not None:
            if question.passage is None:
                raise ValueError("Seçenekli sorunun okuma metni eksik.")

            prompt = build_reading_prompt(
                passage=question.passage,
                question=question.question_text,
                choices=question.choices,
            )
        else:
            prompt = question.question_text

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
        )

    return prepared


def save_execution_answer(
    session_factory: sessionmaker[Session],
    prepared: PreparedQuestion,
    response_text: str,
) -> int:
    if not response_text.strip():
        raise ValueError("Model cevabı boş olamaz.")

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
