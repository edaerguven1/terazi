import os

from dotenv import load_dotenv

from logging_config import configure_logging
from model_client import AigencyClient, ModelClientError
from response_parser import parse_answer


def main() -> None:
    configure_logging()
    load_dotenv()

    client = AigencyClient(
        base_url=os.environ["AIGENCY_BASE_URL"],
        token=os.environ["AIGENCY_API_TOKEN"],
        assistant_id=int(os.environ["AIGENCY_ASSISTANT_ID"]),
    )

    prompt = (
        "Türkiye'nin başkenti neresidir?\n"
        'Yanıtını yalnızca {"answer": "şehir adı"} biçiminde '
        "geçerli bir JSON nesnesi olarak ver. "
        "Markdown veya ek açıklama kullanma."
    )

    result = client.ask(prompt)
    raw_text = result["message"]

    print("Modelin ham cevabı:", repr(raw_text))
    print("Ayrıştırılmış cevap:", parse_answer(raw_text))


if __name__ == "__main__":
    try:
        main()
    except (ModelClientError, ValueError, TypeError) as exc:
        print("İşlem tamamlanamadı:", str(exc))
