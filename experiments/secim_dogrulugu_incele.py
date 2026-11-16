import argparse
import hashlib
import json
from pathlib import Path

from sqlalchemy import text

import choice_analysis
import scoring
from choice_analysis import analyze_saved_choices
from database import SessionLocal


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ham cevaplardan ek seçim incelemesi; veritabanına yazmaz."
    )
    parser.add_argument("--run-id", type=int, required=True)
    args = parser.parse_args()
    with SessionLocal() as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        report = analyze_saved_choices(db, args.run_id)
    report["analysis_source_sha256"] = hashlib.sha256(
        Path(choice_analysis.__file__).read_bytes()
    ).hexdigest()
    report["parser_source_sha256"] = hashlib.sha256(
        Path(scoring.__file__).read_bytes()
    ).hexdigest()
    output = Path(__file__).resolve().parents[1] / "results"
    path = (
        output
        / f"run_{args.run_id}_{report['analysis_version'].replace('-', '_')}.json"
    )
    output.mkdir(exist_ok=True)
    path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("Yöntem:", report["analysis_version"], "| Kural:", report["parser_rule"])
    print("Sonuç sonrası ek inceleme; eski puanlar değiştirilmedi.")
    print("Toplam:", report["total"])
    print("Doğru:", report["correct"], "Yanlış:", report["wrong"])
    print("Seçimi çıkarılamayan:", report["unresolved"])
    print(f"Seçim doğruluğu: %{report['selection_accuracy'] * 100:.1f}")
    print("Dosya:", path)


if __name__ == "__main__":
    main()
