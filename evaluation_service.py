import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from model_client import AigencyClient
from models import Answer, Model, Question, QuestionExecution, Run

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
    db: Session,
    client: AigencyClient,
    run_id: int,
    question_id: int,
) -> Answer:
    run, question = validate_run_question(
        db,
        run_id,
        question_id,
    )

    statement = select(Answer).where(
        Answer.run_id == run.id,
        Answer.question_id == question.id,
    )
    existing_answer = db.scalar(statement)

    if existing_answer is not None:
        raise ValueError("Bu koşuda soru zaten cevaplanmış.")

    model = db.get(Model, run.model_id)

    if model is None:
        raise ValueError("Koşunun model kaydı bulunamadı.")

    if model.provider != "aigency":
        raise ValueError("Modelin sağlayıcısı AIGENCY değil.")

    if model.assistant_id != client.assistant_id:
        raise ValueError("Model kaydı ile istemcinin asistan kimliği eşleşmiyor.")

    logger.info(
        "Soru model çağrısına hazır: run_id=%s question_id=%s model_id=%s",
        run_id,
        question_id,
        run.model_id,
    )

    result = client.ask(question.question_text)

    answer = Answer(
        run_id=run.id,
        question_id=question.id,
        response_text=result["message"],
    )

    try:
        db.add(answer)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.error(
            "Cevap kaydedilemedi: run_id=%s question_id=%s",
            run_id,
            question_id,
        )
        raise

    db.refresh(answer)

    logger.info(
        "Cevap kaydedildi: answer_id=%s run_id=%s question_id=%s",
        answer.id,
        run_id,
        question_id,
    )

    return answer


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

        execution_id = claim_question_execution(
            db,
            run_id,
            question_id,
        )

        prepared = PreparedQuestion(
            execution_id=execution_id,
            run_id=run_id,
            question_id=question_id,
            question_text=question.question_text,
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
