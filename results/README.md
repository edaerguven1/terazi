# Sonuç dosyaları

Bu klasörün kökünde güncel ölçüm, doğrulama ve yeniden üretilebilirlik
çıktıları tutulur. Geliştirme denemeleri, yarım koşular ve eski protokol
çıktıları `archive/` altındadır.

Altı final koşusunun birlikte yorumu, eşli farkları ve sınırlamaları:
[Final sonuç raporu](../docs/final-sonuc-raporu.md).

## Güncel çıktılar

- `kurulum-provasi.json`: 16 Kasım boş DB kurulumu, 100+100 altkümenin
  farklı set kimlikleriyle yüklenmesi, tekrar yüklemede kayıt çoğalmaması ve
  ayrı DB'ye geri yükleme doğrulaması. Gerçek DB yedeği Git dışındaki
  `maintenance_backups/` klasöründedir; JSON yalnızca kontrol kanıtıdır.

- `run_13.csv`: tamamlanmış Belebele Koşu 13 ham cevapları.
- `run_13_summary.json`: Koşu 13 çalışma özeti.
- `run_13_choice_analysis_v2.json`: Koşu 13 güncel seçim analizi.
- `run_15_choice_analysis_v2.json`: tamamlanmış Koşu 15 güncel seçim analizi.
- `run_18.csv`: tamamlanmış EVREN Gemma Belebele Koşu 18 ham cevapları,
  puanları, bitiş nedenleri, süreleri ve token kullanımları.
- `run_18_summary.json`: Koşu 18 yöntem, sonuç ve kaynak kullanım özeti.
- `run_19.csv`: aynı final protokolüyle tamamlanan yerel Erk-14B
  Belebele Koşu 19 ham cevapları, puanları, bitiş nedenleri, süreleri ve
  token kullanımları.
- `run_19_summary.json`: Koşu 19 yöntem, sonuç ve kaynak kullanım özeti.
- `run_20.csv`: aynı final protokolüyle tamamlanan AIGENCY Alparslan
  Belebele Koşu 20 ham cevapları, puanları ve süreleri.
- `run_20_summary.json`: Koşu 20 yöntem, sonuç ve kaynak kullanım özeti.
- `run_20_credit.json`: Koşu 20 öncesi/sonrası AIGENCY bakiyesi ve gözlenen
  net kredi azalması.
- `run_21.csv`, `run_21_summary.json`: final protokollü EVREN Gemma
  TurkMorfBench Koşu 21 cevapları ve özeti.
- `run_22.csv`, `run_22_summary.json`: final protokollü yerel Erk-14B
  TurkMorfBench Koşu 22 cevapları ve özeti.
- `run_23.csv`, `run_23_summary.json`: final protokollü AIGENCY Alparslan
  TurkMorfBench Koşu 23 cevapları ve özeti.
- `run_23_credit.json`: Koşu 23 kredi ölçümü ve denetlenebilir kurtarma
  kaydı. Kesinti anındaki ayrıntılı kanıt ayrıca
  `archive/run_23_failure_analysis.json` içinde tutulur.
- `run_12_partial.json`: tamamlanmamış Gemma koşusunun mevcut kaydı; sonuç
  olarak yorumlanmamalıdır.
- `baglam_on_kontrol.json`, `butceli_baglam_128_256.json` ve
  `yerel_sunucu_kontrolu.json`: bağlam/sunucu doğrulama kanıtları.

Arşiv dosyaları silinmemiştir; yöntem belgelerindeki tarihsel sonuç
bağlantıları yeni konumlarına güncellenmiştir.
