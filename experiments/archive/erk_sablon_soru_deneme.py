import os

from database import SessionLocal
from local_model_client import LocalModelClient
from models import Question
from question_prompts import build_question_prompt


def main() -> None:
    with SessionLocal() as db:
        question = db.get(Question, 1803)

        if question is None:
            raise ValueError("Deneme sorusu bulunamadı.")

        prompt = build_question_prompt(question)
        expected = question.expected_answer

    client = LocalModelClient(
        base_url=os.environ["LOCAL_MODEL_BASE_URL"],
        model_identifier=os.environ["LOCAL_MODEL_IDENTIFIER"],
    )

    result = client.ask(prompt)

    print("Ham cevap:", repr(result["message"]))
    print("Beklenen harf:", expected)


if __name__ == "__main__":
    main()
