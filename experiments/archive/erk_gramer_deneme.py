import os

import httpx

from database import SessionLocal
from local_model_client import LOCAL_GENERATION_SETTINGS
from models import Question
from question_prompts import build_question_prompt


def main() -> None:
    with SessionLocal() as db:
        question = db.get(Question, 1803)

        if question is None:
            raise ValueError("Deneme sorusu bulunamadı.")

        if question.choices is None or len(question.choices) != 4:
            raise ValueError("Bu deneme dört seçenekli bir soru gerektiriyor.")

        prompt = build_question_prompt(question)
        expected = question.expected_answer

    base_url = os.environ["LOCAL_MODEL_BASE_URL"].rstrip("/")
    model_identifier = os.environ["LOCAL_MODEL_IDENTIFIER"]
    letters = "ABCD"
    grammar = f"root ::= [{letters}]"

    print("Gramer:", grammar, flush=True)
    print("Yerel model çağrısı başladı.", flush=True)

    response = httpx.post(
        f"{base_url}/v1/chat/completions",
        json={
            "model": model_identifier,
            "messages": [{"role": "user", "content": prompt}],
            **LOCAL_GENERATION_SETTINGS,
            "grammar": grammar,
            "stream": False,
        },
        timeout=180.0,
        follow_redirects=False,
    )
    response.raise_for_status()
    data = response.json()

    if data.get("model") != model_identifier:
        raise ValueError("Yanıttaki model kimliği eşleşmiyor.")

    choice = data["choices"][0]

    print("Ham cevap:", repr(choice["message"]["content"]))
    print("Bitiş nedeni:", choice["finish_reason"])
    print("Beklenen harf:", expected)
    print("Bu tek soruluk teşhis denemesi veritabanına kaydedilmedi.")


if __name__ == "__main__":
    main()
