import json


def parse_answer(raw_text: str) -> str:
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        raise ValueError("Model cevabı geçerli JSON değil.") from None

    if not isinstance(data, dict):
        raise TypeError("Model cevabı bir JSON nesnesi olmalı.")

    answer = data.get("answer")

    if not isinstance(answer, str):
        raise TypeError("Cevapta metin türünde answer alanı bulunmalı.")

    answer = answer.strip()

    if not answer:
        raise ValueError("Cevap boş olamaz.")

    return answer
