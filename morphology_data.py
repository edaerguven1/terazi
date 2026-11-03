from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MorphologyQuestion:
    source_id: str
    category: str
    task: str
    stem: str
    choices: tuple[str, ...]
    correct_index: int
    is_real: bool
    pronunciation: str | None = None


def convert_turkmorfbench_record(
    record: dict[str, Any],
    source_id: str,
) -> MorphologyQuestion:
    choices = record["secenek"]
    correct_index = record["altin_sira"]

    if not isinstance(choices, list) or not 3 <= len(choices) <= 5:
        raise ValueError("Üç ile beş arasında seçenek gerekli.")

    if any(not isinstance(choice, str) or not choice.strip() for choice in choices):
        raise ValueError("Seçenekler dolu metinlerden oluşmalı.")

    if type(correct_index) is not int or not 0 <= correct_index < len(choices):
        raise ValueError("Doğru seçenek konumu geçersiz.")

    if choices[correct_index] != record["altin"]:
        raise ValueError("Doğru seçenek ile altın cevap eşleşmiyor.")

    return MorphologyQuestion(
        source_id=source_id,
        category=record["kova"],
        task=record["gorev"],
        stem=record["govde"],
        choices=tuple(choices),
        correct_index=correct_index,
        is_real=record["gercek"],
        pronunciation=record.get("okunus"),
    )


def get_morphology_instruction(
    question: MorphologyQuestion,
) -> str:
    if question.category == "istisna_ozel_ad" and question.task == "yonelme":
        return "Verilen özel ada yönelme hâli eki getir."

    raise ValueError("Bu kategori ve görev için istem açıklaması tanımlı değil.")
