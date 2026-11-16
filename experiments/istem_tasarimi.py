import os

from dotenv import load_dotenv

from logging_config import configure_logging
from model_client import AigencyClient, ModelClientError

question = "Fransa'nın başkenti neresidir?"

zero_shot_prompt = (
    "Aşağıdaki soruyu cevapla. "
    "Yalnızca şehir adını yaz; açıklama ekleme.\n\n"
    f"Soru: {question}\n"
    "Cevap:"
)

few_shot_prompt = (
    "Aşağıdaki soruyu cevapla. "
    "Yalnızca şehir adını yaz; açıklama ekleme.\n\n"
    "Soru: Türkiye'nin başkenti neresidir?\n"
    "Cevap: Ankara\n\n"
    "Soru: Almanya'nın başkenti neresidir?\n"
    "Cevap: Berlin\n\n"
    f"Soru: {question}\n"
    "Cevap:"
)

print("ZERO-SHOT İSTEM:\n")
print(zero_shot_prompt)

print("\nFEW-SHOT İSTEM:\n")
print(few_shot_prompt)

if __name__ == "__main__":
    load_dotenv()
    configure_logging()

    client = AigencyClient(
        base_url=os.environ["AIGENCY_BASE_URL"],
        token=os.environ["AIGENCY_API_TOKEN"],
        assistant_id=int(os.environ["AIGENCY_ASSISTANT_ID"]),
    )

    for label, prompt in [
        ("Zero-shot", zero_shot_prompt),
        ("Few-shot", few_shot_prompt),
    ]:
        try:
            result = client.ask(prompt)
        except ModelClientError as exc:
            print(f"{label} başarısız: {exc}")
            break

        print(f"\n{label} cevabı:", repr(result["message"]))
        print("Kalan kredi:", result.get("remaining_credit"))
