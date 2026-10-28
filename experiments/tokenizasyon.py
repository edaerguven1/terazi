import csv
from pathlib import Path

from transformers import AutoTokenizer

texts = [
    "Bugün evlerimizden erkenden çıktık.",
    "Arkadaşlarımızla görüşemeyecekmişiz.",
    "Veritabanı bağlantısı başarıyla oluşturuldu.",
    "İstanbul'da yağmur yağıyor; sıcaklık 12 derece.",
    "Yapay zekâ modellerinin başarımını nasıl ölçebiliriz?",
]

tokenizer_names = [
    "ecloudtech/Erk-14B",
    "Qwen/Qwen3-14B",
    "openai-community/gpt2",
]

results = []

for name in tokenizer_names:
    tokenizer = AutoTokenizer.from_pretrained(
        name,
        trust_remote_code=False,
    )

    print("\nTokenizer:", name)

    for text in texts:
        token_ids = tokenizer.encode(text, add_special_tokens=False)
        results.append(
            {
                "tokenizer": name,
                "text": text,
                "token_count": len(token_ids),
            }
        )

        print("Metin:", text)
        print("Token sayısı:", len(token_ids))

output_path = Path(__file__).parent / "tokenizasyon_sonuclari.csv"

with output_path.open("w", encoding="utf-8-sig", newline="") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["tokenizer", "text", "token_count"],
    )
    writer.writeheader()
    writer.writerows(results)

print("\nSonuç dosyası:", output_path)
