import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

from local_model_client import LOCAL_GENERATION_SETTINGS
from prompts import build_reading_prompt
from scoring import evaluate_choice

QUESTIONS = [
    (
        "Mavi defter dolapta.",
        "Defter nerede?",
        ["Masada", "Dolapta", "Çantada", "Rafta"],
        "B",
    ),
    (
        "Kütüphane 09.00'da açılıyor.",
        "Açılış saati ne?",
        ["08.00", "10.00", "12.00", "09.00"],
        "D",
    ),
    (
        "Havuz yalnızca cuma açık.",
        "Hangi gün açık?",
        ["Cuma", "Pazar", "Salı", "Pazartesi"],
        "A",
    ),
    (
        "Tren Ankara'dan Konya'ya gidiyor.",
        "Varış şehri ne?",
        ["İzmir", "Bursa", "Konya", "Adana"],
        "C",
    ),
    (
        "Kutuda üç kırmızı, iki mavi kalem var.",
        "Toplam kaç kalem?",
        ["4", "5", "6", "3"],
        "B",
    ),
    (
        "Ece, Ali'den; Ali, Mert'ten önce geldi.",
        "İlk kim geldi?",
        ["Ali", "Mert", "Belirsiz", "Ece"],
        "D",
    ),
    (
        "Yağmur nedeniyle etkinlik salona taşındı.",
        "Etkinlik nerede yapılacak?",
        ["Salonda", "Bahçede", "Sokakta", "Parkta"],
        "A",
    ),
    (
        "Ela, yağmur beklendiği için şemsiye aldı.",
        "Beklenen hava ne?",
        ["Güneş", "Kar", "Yağmur", "Rüzgâr"],
        "C",
    ),
    (
        "Otobüs 14.10'da kalktı, yolculuk 30 dakika sürdü.",
        "Varış saati ne?",
        ["14.30", "14.40", "14.50", "15.10"],
        "B",
    ),
    (
        "Can çay yerine kahve içti.",
        "Ne içti?",
        ["Kahve", "Çay", "Su", "Süt"],
        "A",
    ),
]


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    load_dotenv(project_root / ".env")
    base_url = os.environ["LOCAL_MODEL_BASE_URL"].rstrip("/")
    model_identifier = os.environ["LOCAL_MODEL_IDENTIFIER"]
    counts = {"correct": 0, "wrong": 0, "invalid": 0, "unfinished": 0, "errors": 0}
    processed = 0
    truncated = 0

    print("Yöntem: grammar-choice-v1; gramer: root ::= [ABCD]", flush=True)
    print("10 sentetik geliştirme sorusu; final başarım ölçümü değildir.", flush=True)

    for number, (passage, question, choices, expected) in enumerate(QUESTIONS, start=1):
        prompt = build_reading_prompt(passage, question, choices)
        print(f"Soru {number}/10 gönderiliyor.", flush=True)
        started_at = time.perf_counter()

        try:
            response = httpx.post(
                f"{base_url}/v1/chat/completions",
                json={
                    "model": model_identifier,
                    "messages": [{"role": "user", "content": prompt}],
                    **LOCAL_GENERATION_SETTINGS,
                    "grammar": "root ::= [ABCD]",
                    "stream": False,
                },
                timeout=180.0,
                follow_redirects=False,
            )
            response.raise_for_status()
            data = response.json()

            if data["model"] != model_identifier:
                raise ValueError("Yanıttaki model kimliği eşleşmiyor.")

            choice = data["choices"][0]
            content = choice["message"]["content"]
            finish_reason = choice["finish_reason"]

            if not isinstance(content, str):
                raise TypeError("Yanıtta metin türünde cevap yok.")

        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            counts["errors"] += 1
            print(
                f"Soru {number}: istek/yanıt hatası ({type(exc).__name__}).", flush=True
            )
            print("İşlemin tamamlandığı bilinmediğinden otomatik tekrar yapılmadı.")
            print("Kalan sorular gönderilmeden deneme durduruldu.")
            break

        elapsed = time.perf_counter() - started_at
        processed += 1

        if finish_reason != "stop":
            counts["unfinished"] += 1
            truncated += finish_reason == "length"
            result = "tamamlanmamış; puanlanmadı"
        else:
            score, valid = evaluate_choice(content, expected, labels="ABCD")
            category = "invalid" if not valid else "correct" if score else "wrong"
            counts[category] += 1
            result = {"invalid": "geçersiz", "correct": "doğru", "wrong": "yanlış"}[
                category
            ]

        print(
            f"Soru {number} | Ham cevap: {content!r} | Beklenen: {expected} | "
            f"Bitiş: {finish_reason} | Süre: {elapsed:.2f} s | Sonuç: {result}",
            flush=True,
        )

    print("İncelenen yanıt:", processed)
    print("Doğru:", counts["correct"])
    print("Yanlış:", counts["wrong"])
    print("Geçersiz:", counts["invalid"])
    print("Tamamlanmamış:", counts["unfinished"])
    print("Uzunluk sınırında kesilen (tamamlanmamışların içinde):", truncated)
    print("İstek/yanıt hatası:", counts["errors"])

    completed = processed - counts["unfinished"]
    if completed:
        print(
            "Geçersiz yanıt oranı (normal tamamlananlarda): "
            f"%{100 * counts['invalid'] / completed:.1f}"
        )

    print("Gramer biçimi sınırlar; bu sonuç serbest biçimde talimata uyumu ölçmez.")
    print("Veritabanına kayıt yapılmadı. Bu sorular final ölçümünde kullanılmayacak.")


if __name__ == "__main__":
    main()
