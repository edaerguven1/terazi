import json
from pathlib import Path

from huggingface_hub import hf_hub_download

from benchmark_data import convert_belebele_record
from logging_config import configure_logging
from prompts import build_reading_prompt

REVISION = "7899cdfa4e1e0d733fd77c848e2c273cb1d32be2"


def main() -> None:
    configure_logging()
    downloaded_path = hf_hub_download(
        repo_id="facebook/belebele",
        repo_type="dataset",
        filename="data/tur_Latn.jsonl",
        revision=REVISION,
    )

    with Path(downloaded_path).open(encoding="utf-8") as file:
        rows = [json.loads(line) for line in file if line.strip()]

    first = rows[0]

    print("Sürüm:", REVISION)
    print("Soru sayısı:", len(rows))
    print("Alanlar:", list(first))
    print("\nİlk soru:", first["question"])

    for number in range(1, 5):
        label = "ABCD"[number - 1]
        print(f"{label}) {first[f'mc_answer{number}']}")

    correct_index = int(first["correct_answer_num"]) - 1
    print("Doğru seçenek:", "ABCD"[correct_index])
    question = convert_belebele_record(
        first,
        source_id=f"belebele:{REVISION}:tur_Latn:0",
    )

    prompt = build_reading_prompt(
        passage=question.passage,
        question=question.question,
        choices=list(question.choices),
    )

    print("Kaynak kimliği:", question.source_id)

    print("\nMODELE GÖNDERİLECEK İSTEM:\n")
    print(prompt)


if __name__ == "__main__":
    main()
