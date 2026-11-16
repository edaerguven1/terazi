from collections.abc import Sequence


def build_reading_prompt(
    passage: str,
    question: str,
    choices: list[str],
) -> str:
    if not passage.strip() or not question.strip():
        raise ValueError("Metin ve soru boş olamaz.")

    if len(choices) != 4 or any(not choice.strip() for choice in choices):
        raise ValueError("Dört adet dolu seçenek gerekli.")

    options = "\n".join(
        f"{label}) {choice}" for label, choice in zip("ABCD", choices, strict=True)
    )

    return (
        "Aşağıdaki metne göre soruyu cevapla.\n"
        "Yalnızca A, B, C veya D harflerinden birini yaz; açıklama ekleme.\n\n"
        f"Metin:\n{passage}\n\n"
        f"Soru:\n{question}\n\n"
        f"{options}\n\n"
        "Cevap:"
    )


def build_morphology_prompt(
    stem: str,
    instruction: str,
    choices: Sequence[str],
    pronunciation: str | None = None,
) -> str:
    if not stem.strip() or not instruction.strip():
        raise ValueError("Gövde ve görev açıklaması boş olamaz.")

    if not 3 <= len(choices) <= 5:
        raise ValueError("Üç ile beş arasında seçenek gerekli.")

    if any(not choice.strip() for choice in choices):
        raise ValueError("Seçenekler boş olamaz.")

    labels = "ABCDE"[: len(choices)]
    options = "\n".join(
        f"{label}) {choice}" for label, choice in zip(labels, choices, strict=True)
    )

    pronunciation_line = f"Okunuş: {pronunciation}\n" if pronunciation else ""

    return (
        "Türkçe biçim bilgisi sorusunu cevapla.\n"
        f"Yalnızca şu harflerden birini yaz: {', '.join(labels)}. "
        "Açıklama ekleme.\n\n"
        f"Görev: {instruction}\n"
        f"Gövde: {stem}\n"
        f"{pronunciation_line}\n"
        f"{options}\n\n"
        "Cevap:"
    )
