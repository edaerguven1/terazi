import os

from database import SessionLocal
from local_model_client import LocalModelClient
from models import Question
from question_prompts import build_question_prompt

EXAMPLES = """Aşağıdaki örneklerde olduğu gibi yalnızca cevap harfini yaz.

Örnek 1
Metin: Mavi anahtar çekmecededir.
Soru: Mavi anahtar nerededir?
A) Rafta
B) Çekmecede
C) Çantada
D) Masada
Cevap: B

Örnek 2
Metin: Deniz, toplantıya otobüsle gitti.
Soru: Deniz toplantıya nasıl gitti?
A) Yürüyerek
B) Trenle
C) Arabayla
D) Otobüsle
Cevap: D

Şimdi aşağıdaki soruyu aynı biçimde cevapla.
"""


def main() -> None:
    with SessionLocal() as db:
        question = db.get(Question, 1803)

        if question is None:
            raise ValueError("Deneme sorusu bulunamadı.")

        base_prompt = build_question_prompt(question)

    client = LocalModelClient(
        base_url=os.environ["LOCAL_MODEL_BASE_URL"],
        model_identifier=os.environ["LOCAL_MODEL_IDENTIFIER"],
    )

    prompts = [
        ("Zero-shot", base_prompt),
        ("Few-shot", EXAMPLES + "\n" + base_prompt),
    ]

    for name, prompt in prompts:
        print(f"{name} çağrısı başladı.", flush=True)
        result = client.ask(prompt)
        print(f"{name} ham cevap:", repr(result["message"]), flush=True)


if __name__ == "__main__":
    main()
