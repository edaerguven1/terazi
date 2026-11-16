import os
from importlib.metadata import version

from dotenv import load_dotenv
from turkmorfbench import veri

from logging_config import configure_logging
from model_client import AigencyClient, ModelClientError
from morphology_data import (
    convert_turkmorfbench_record,
    get_morphology_instruction,
)
from prompts import build_morphology_prompt
from scoring import evaluate_choice


def main() -> None:
    load_dotenv()
    configure_logging()

    record = veri.yukle(katman="cekirdek")[0]
    source_id = f"turkmorfbench:{version('turkmorfbench')}:cekirdek:{record['kimlik']}"
    question = convert_turkmorfbench_record(record, source_id)

    prompt = build_morphology_prompt(
        stem=question.stem,
        instruction=get_morphology_instruction(question),
        choices=question.choices,
        pronunciation=question.pronunciation,
    )

    labels = "ABCDE"[: len(question.choices)]
    expected = labels[question.correct_index]

    client = AigencyClient(
        base_url=os.environ["AIGENCY_BASE_URL"],
        token=os.environ["AIGENCY_API_TOKEN"],
        assistant_id=int(os.environ["AIGENCY_ASSISTANT_ID"]),
    )

    try:
        result = client.ask(prompt)
    except ModelClientError as exc:
        print("Çağrı tamamlanamadı:", str(exc))
        print("Otomatik yeniden deneme yapılmadı.")
        return

    score, valid = evaluate_choice(
        response=result["message"],
        expected=expected,
        labels=labels,
    )

    print("Kaynak:", question.source_id)
    print("Asistan ID:", client.assistant_id)
    print("Model cevabı:", repr(result["message"]))
    print("Beklenen harf:", expected)
    print("Puan:", score)
    print("Biçim geçerli:", valid)
    print("Sohbet kimliği:", result["chat_id"])
    print("Kalan kredi:", result.get("remaining_credit"))
    print("Bu tek madde bağlantı denemesidir; genel başarı ölçümü değildir.")


if __name__ == "__main__":
    main()
