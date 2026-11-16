import json
from collections import Counter
from importlib.metadata import version

from turkmorfbench import veri

from morphology_data import (
    convert_turkmorfbench_record,
    get_morphology_instruction,
)
from prompts import build_morphology_prompt


def main() -> None:
    maddeler = veri.yukle(katman="cekirdek")
    ilk_madde = maddeler[0]

    print("Paket sürümü:", version("turkmorfbench"))
    print("Madde sayısı:", len(maddeler))

    secenek_sayilari = Counter(len(madde["secenek"]) for madde in maddeler)
    print(
        "Seçenek sayısı dağılımı:",
        dict(sorted(secenek_sayilari.items())),
    )
    package_version = version("turkmorfbench")
    questions = []

    for record in maddeler:
        source_id = f"turkmorfbench:{package_version}:cekirdek:{record['kimlik']}"
        question = convert_turkmorfbench_record(record, source_id)
        questions.append(question)

    print("Dönüştürülen madde sayısı:", len(questions))
    print("İlk kaynak kimliği:", questions[0].source_id)
    print("İlk doğru cevap konumu:", questions[0].correct_index)
    print("Alanlar:", list(ilk_madde))
    print("\nİlk madde:")
    print(json.dumps(ilk_madde, ensure_ascii=False, indent=2))
    first_question = questions[0]

    prompt = build_morphology_prompt(
        stem=first_question.stem,
        instruction=get_morphology_instruction(first_question),
        choices=first_question.choices,
        pronunciation=first_question.pronunciation,
    )

    print("\nMODELE GÖNDERİLECEK UYARLANMIŞ İSTEM:\n")
    print(prompt)


if __name__ == "__main__":
    main()
