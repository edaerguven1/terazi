import logging

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from model_client import AigencyClient
from models import Answer, Model, Question, Run

logger = logging.getLogger(__name__)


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
