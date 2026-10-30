from dataclasses import dataclass


@dataclass(frozen=True)
class ReadingQuestion:
    source_id: str
    passage: str
    question: str
    choices: tuple[str, ...]
    correct_index: int


def convert_belebele_record(
    record: dict[str, str],
    source_id: str,
) -> ReadingQuestion:
    passage = record["flores_passage"]
    question = record["question"]
    choices = tuple(record[f"mc_answer{number}"] for number in range(1, 5))
    correct_index = int(record["correct_answer_num"]) - 1

    if not passage.strip() or not question.strip():
        raise ValueError("Metin ve soru boş olamaz.")

    if any(not choice.strip() for choice in choices):
        raise ValueError("Seçenekler boş olamaz.")

    if not 0 <= correct_index < len(choices):
        raise ValueError("Doğru seçenek numarası geçersiz.")

    return ReadingQuestion(
        source_id=source_id,
        passage=passage,
        question=question,
        choices=choices,
        correct_index=correct_index,
    )
