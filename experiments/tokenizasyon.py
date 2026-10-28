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

tokenizer_revisions = {
    "ecloudtech/Erk-14B": "8584b14a829d5cc803bc227f44e9012e36e8ad04",
    "Qwen/Qwen3-14B": "40c069824f4251a91eefaf281ebe4c544efd3e18",
    "openai-community/gpt2": "607a30d783dfa663caf39e06633721c8d4cfcd7e",
}

results = []

for name, revision in tokenizer_revisions.items():
    tokenizer = AutoTokenizer.from_pretrained(
        name,
        revision=revision,
        trust_remote_code=False,
    )

    print("\nTokenizer:", name)

    for text in texts:
        token_ids = tokenizer.encode(text, add_special_tokens=False)
        results.append(
            {
                "tokenizer": name,
                "text": text,
                "revision": revision,
                "token_count": len(token_ids),
            }
        )

        print("Metin:", text)
        print("Token sayısı:", len(token_ids))

output_path = Path(__file__).parent / "tokenizasyon_sonuclari.csv"

with output_path.open("w", encoding="utf-8-sig", newline="") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["tokenizer", "revision", "text", "token_count"],
    )
    writer.writeheader()
    writer.writerows(results)

print("\nSonuç dosyası:", output_path)
