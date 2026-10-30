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
