import logging

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from evaluation_service import ask_and_save_answer
from model_client import AigencyClient
from models import Answer, Model, Question, Run
from prompts import build_reading_prompt
from scoring_service import score_saved_answer

logger = logging.getLogger(__name__)


def evaluate_question(
    session_factory: sessionmaker[Session],
    client: AigencyClient,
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
    client: AigencyClient,
    run_id: int | None = None,
) -> list[int]:
    with session_factory.begin() as db:
        if run_id is None:
            run = select_queued_run(db, client.assistant_id)

            if run is None:
                return []
        else:
            run = db.get(Run, run_id, with_for_update=True)

            if run is None:
                raise ValueError("Koşu bulunamadı.")

            if run.status not in ("pending", "failed"):
                raise ValueError("Koşu başlatılmaya uygun değil.")

        run_id = run.id
        model = db.get(Model, run.model_id)

        if (
            model is None
            or model.provider != "aigency"
            or model.assistant_id != client.assistant_id
        ):
            raise ValueError("Koşunun modeli istemciyle eşleşmiyor.")

        questions = db.scalars(
            select(Question)
            .where(Question.benchmark_id == run.benchmark_id)
            .order_by(Question.id)
        ).all()

        if not questions:
            raise ValueError("Kıyaslama setinde soru yok.")

        for question in questions:
            if question.passage is None or question.choices is None:
                raise ValueError("Koşudaki sorunun metni veya seçenekleri eksik.")

            build_reading_prompt(
                question.passage,
                question.question_text,
                question.choices,
            )

            if question.expected_answer not in ("A", "B", "C", "D"):
                raise ValueError("Koşudaki sorunun doğru seçeneği geçersiz.")

        question_ids = [question.id for question in questions]
        run.status = "running"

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

    except (Exception, KeyboardInterrupt):
        try:
            with session_factory.begin() as db:
                run = db.get(Run, run_id)
                run.status = "failed"
        except SQLAlchemyError:
            logger.error(
                "Koşunun hata durumu kaydedilemedi: run_id=%s",
                run_id,
            )
        raise

    return answer_ids


def select_queued_run(
    db: Session,
    assistant_id: int,
) -> Run | None:
    statement = (
        select(Run)
        .join(Model, Run.model_id == Model.id)
        .where(
            Run.status == "queued",
            Model.provider == "aigency",
            Model.assistant_id == assistant_id,
        )
        .order_by(Run.id)
        .limit(1)
        .with_for_update(of=Run, skip_locked=True)
    )

    return db.scalar(statement)
