import os

from sqlalchemy.exc import SQLAlchemyError

from database import SessionLocal
from evaluation_service import ask_and_save_answer
from logging_config import configure_logging
from model_client import AigencyClient, ModelClientError
from models import Answer, Benchmark, Model, Question, Run


def main() -> None:
    configure_logging()
    assistant_id = int(os.environ["AIGENCY_ASSISTANT_ID"])

    client = AigencyClient(
        base_url=os.environ["AIGENCY_BASE_URL"],
        token=os.environ["AIGENCY_API_TOKEN"],
        assistant_id=assistant_id,
    )

    # Deneme için birbirine bağlı kayıtları hazırla.
    with SessionLocal.begin() as db:
        model = Model(
            name="Alparslan API denemesi",
            provider="aigency",
            assistant_id=assistant_id,
        )
        benchmark = Benchmark(name="Tek soru bağlantı denemesi")

        db.add_all([model, benchmark])
        db.flush()

        question = Question(
            benchmark_id=benchmark.id,
            question_text=("Türkiye'nin başkenti neresidir? Yalnızca şehir adını yaz."),
            expected_answer="Ankara",
        )
        run = Run(
            model_id=model.id,
            benchmark_id=benchmark.id,
        )

        db.add_all([question, run])
        db.flush()

        run_id = run.id
        question_id = question.id

    print("Hazırlanan koşu ID:", run_id)
    print("Hazırlanan soru ID:", question_id)

    # Gerçek modeli çağır ve cevabı servis üzerinden kaydet.
    answer_id = ask_and_save_answer(
        session_factory=SessionLocal,
        client=client,
        run_id=run_id,
        question_id=question_id,
    )

    # Yeni oturum açarak kaydın veritabanında olduğunu doğrula.
    with SessionLocal() as db:
        saved_answer = db.get(Answer, answer_id)

        if saved_answer is None:
            raise ValueError("Kaydedilen cevap bulunamadı.")

        print("Cevap ID:", saved_answer.id)
        print("Koşu ID:", saved_answer.run_id)
        print("Soru ID:", saved_answer.question_id)
        print("Veritabanından okunan cevap:", saved_answer.response_text)


if __name__ == "__main__":
    try:
        main()
    except (ModelClientError, ValueError) as exc:
        print("İşlem tamamlanamadı:", str(exc))
    except SQLAlchemyError:
        print("Veritabanı işlemi başarısız oldu.")
