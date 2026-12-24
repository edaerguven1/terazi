# Terazi

[![CI](https://github.com/edaerguven1/terazi/actions/workflows/ci.yml/badge.svg)](https://github.com/edaerguven1/terazi/actions/workflows/ci.yml)

**Türkçe dil modellerini aynı sorularla ölçen, puanlayan ve aralarındaki farkın
ne kadar güvenilir olduğunu gösteren değerlendirme sistemi.**

Python 3.12 · FastAPI · PostgreSQL · SQLAlchemy · Docker · pytest

[English summary](#english-summary)

![Terazi paneli: üç modelin iki kıyaslama setindeki sonuçları ve eşli farkları](docs/images/panel.png)

## Sonuçlar

Üç model, iki Türkçe kıyaslama setinden seçilen 100'er soruyu yanıtladı
(toplam 600 yanıt). Köşeli parantezler %95 güven aralığıdır.

| Model | Belebele (okuduğunu anlama) | TurkMorfBench (biçim bilgisi) | Yalnızca harfle yanıt |
| --- | ---: | ---: | ---: |
| Gemma 4 31B | **%93** [87–98] | %87 [80–93] | %99 |
| Alparslan (AIGENCY) | %88 [81–94] | **%90** [84–95] | %98,5 |
| Erk-14B Q4_K_M (yerel) | %88 [81–94] | %60 [50–69] | %0 |

- **Okuduğunu anlamada net bir kazanan yok.** Bütün eşli fark aralıkları sıfırı içeriyor.
- **Biçim bilgisinde yerel Erk geride.** Fark Gemma'ya göre 27, Alparslan'a göre 30
  yüzde puan; iki aralık da sıfırı içermiyor.
- **Doğru yanıt ile talimata uyum ayrı şeyler.** Erk, Belebele'de %88 doğru yaptı ama
  "yalnızca harf yaz" talimatına hiç uymadı. Bu yüzden iki ölçü ayrı raporlanıyor.

Sonuçlar bu altkümelere ve kayıtlı çalışma koşullarına aittir, genel bir model
sıralaması değildir. Yöntem ve sınırlamalar: [final sonuç raporu](docs/final-sonuc-raporu.md).

## Nasıl çalışıyor?

```mermaid
flowchart LR
    P[Panel] --> A[FastAPI]
    A -->|koşuyu kuyruğa al| DB[(PostgreSQL)]
    DB -->|SKIP LOCKED| W[Worker]
    W --> M[AIGENCY / EVREN / llama.cpp]
    M -->|ham yanıt| W
    W -->|yanıt ve puan| DB
    DB --> R[Bootstrap ve eşli karşılaştırma]
    R --> A
```

Öne çıkan tasarım kararları:

- **Mükerrer çağrı koruması.** Soru, modele gönderilmeden önce veritabanında sahiplenilir.
  Sonucu belirsiz kalan ücretli çağrı otomatik tekrarlanmaz.
- **Kaldığı yerden devam.** Yarıda kesilen koşu, kayıtlı yanıtları yeniden sormaz.
- **Adil karşılaştırma.** Soru ve istemlerin SHA-256 özeti koşuya kaydedilir; içeriği
  veya yöntemi farklı koşuların karşılaştırılması reddedilir.
- **Belirsizlik raporlanır.** Farklar, aynı metne veya gövdeye ait soruları birlikte
  örnekleyen eşli bootstrap ile hesaplanır (2.000 tekrar).
- **Ham yanıt korunur.** Puanlar kayıtlı yanıtlardan yeniden hesaplanabilir.

## Hızlı başlangıç

Python 3.12 ve Docker gerekir. API anahtarı gerekmez, model çağrısı yapılmaz.

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

`.env` içinde `DOCKER_DB_PASSWORD` için bir parola belirleyin. Aşağıdaki komutlar için
`DB_PORT=5433`, `DB_NAME=terazi_docker`, `DB_USER=terazi` yapın ve `DB_PASSWORD`
alanına aynı parolayı yazın. Ardından:

```powershell
docker compose up -d --build
python -m experiments.demo_yukle
```

İkinci komut soru setlerini ve kayıtlı altı koşuyu yükler, 600 yanıtı yeniden puanlar
ve yayımlanan sonuçlarla eşleştiğini doğrular. Belebele'yi indirmek için internet gerekir.

Panel: http://127.0.0.1:8001 · API dokümanı: http://127.0.0.1:8001/docs

API'de kimlik doğrulama yoktur; yalnızca yerel kullanım içindir.

## Testler

Testler gerçek PostgreSQL üzerinde çalışır, model API'si çağırmaz. Ayrı bir
`terazi_test` veritabanı gerekir; bkz. [test kurulumu](docs/kullanim.md#testler).

```powershell
python -m pytest
python -m ruff check .
```

## Belgeler

| Konu | Belge |
| --- | --- |
| Sağlayıcılar, Docker profilleri ve bütün komutlar | [Ayrıntılı kullanım](docs/kullanim.md) |
| Ölçümler ve sınırlamalar | [Final sonuç raporu](docs/final-sonuc-raporu.md) · [PDF özeti](output/pdf/Terazi_Benchmark_Sonuclari.pdf) |
| Puanlama ve istatistik | [Değerlendirme yöntemi](docs/degerlendirme-yontemi.md) |
| Mimari ve işletim | [Devir rehberi](docs/devir-rehberi.md) · [Veritabanı şeması](docs/veritabani-semasi.md) |
| Hata ve kurtarma | [Arka plan koşuları](docs/arka-plan-kosulari.md) |

## English summary

Terazi ("scales") is an evaluation system for Turkish language models. It runs models
from three providers, including a local llama.cpp server, against the same questions,
stores every raw response, scores it, and reports how certain the differences are.

- **Results:** 3 models × 2 Turkish benchmarks × 100 questions = 600 scored responses.
  No clear winner in reading comprehension (88–93%). In morphology, the quantized local
  Erk-14B (60%) trails Gemma 4 31B (87%) and Alparslan (90%), and both gaps have 95%
  confidence intervals that exclude zero.
- **Reliability:** PostgreSQL-backed job queue, resumable runs, and per-question claims
  that prevent duplicate paid API calls.
- **Statistics:** paired, grouped bootstrap confidence intervals. Runs with different
  questions, prompts or methods cannot be compared.
- **Try it:** follow the [quick start](#hızlı-başlangıç). It loads the recorded results
  and re-scores them without calling any model.

These results describe two 100-question subsets, not overall Turkish ability.

## Veri kaynakları

- [Belebele](https://huggingface.co/datasets/facebook/belebele), Türkçe bölüm, CC BY-SA 4.0
- TurkMorfBench 3.8.0, çekirdek katman; harf seçmeli uyarlama
  ([ayrıntı](docs/turkmorfbench-uyarlamasi.md))
