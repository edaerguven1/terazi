# Terazi — bütçeli final ölçüm raporu

Rapor tarihi: 15 Kasım 2026. Ölçümler: 12–13 Kasım 2026.
Protokol: `final-choice-v3`.

Üç model, iki sabit 100 soruluk altkümede toplam 600 kayıtlı cevapla
değerlendirildi. Altı koşu tamamlandı. Bu rapor kaynak setlerin tamamının
çalıştırıldığını veya modellerin genel Türkçe başarımını ölçtüğünü iddia etmez.
16 Kasım 2026 tarihli kullanıcı talimatı doğrultusunda bu bütçeli kapsamın
mentör kabulü tamamlanmış esas alınmıştır; kapsamın sınırlamaları korunur.

## Kapsam ve yöntem

| Set | Kaynak | Bu ölçümün kapsamı |
| --- | --- | --- |
| Belebele Türkçe | 900 soru; `tur_Latn`, revision `7899cdfa4e1e0d733fd77c848e2c273cb1d32be2` | 100 farklı metinden birer soru |
| TurkMorfBench | 3.8.0, 1.836 maddelik çekirdek katman | 100 farklı gövde; 14 kategori; harf seçmeli uyarlama |

Seçim seed'i 42'dir. Bilinen geliştirme metinleri/gövdeleri dışlandı.
Belebele'de metin grubu, ardından o gruptan soru seçildi. TurkMorfBench'te
kategori büyüklüklerine yaklaşık orantılı, kategori başına en az bir madde
içeren kotalar kullanıldı. Morfoloji altkümesinde 74 üç seçenekli ve
26 dört seçenekli soru vardır; beş seçenekli madde yoktur. Ham puanlar,
tam kaynakların ağırlıklı nüfus tahmini olarak yorumlanmamalıdır.

Üç model her sette aynı kaynak kimliklerini, kullanıcı istemlerini ve
seçenek sırasını gördü. Doğru cevap modele gönderilmedi. Manifestteki
`source_sha256` ve `prompts_sha256` değerleri koşu ayarlarına kaydedildi.
Seçim manifestindeki eski ayrıştırıcı alanı tarihsel hazırlık bilgisidir;
bu raporun etkin yöntemi final protokol dosyası ve koşu `settings` kayıtlarıdır.

- Üretim: bütün modellerde serbest üretim (`free-text-v1`), gramer yok.
- Ayrıştırma: `leading-choice-v2`; tek harf veya baştaki açık `B)` / `B.`
  seçimi kabul edilir. Farklı seçeneklerin birlikte belirtilmesi reddedilir.
  Seçim çıkarılırken doğru cevap kullanılmaz.
- Ana puan: doğru seçim sayısı / bütün sorular. Seçimi çıkarılamayan yanıt
  paydada kalır ve sıfır puan alır.
- Katı biçim uyumu: yalnızca istenen tek harfle verilen yanıtların oranı;
  doğruluktan ayrı bir talimat uyumu ölçüsüdür.
- Boş olmayan `finish_reason=length` yanıtları ham olarak saklanır ve aynı
  ayrıştırıcıyla puanlanır. Kesilme ayrıca raporlanır.
- %95 aralıklar: metin/gövde gruplu bootstrap, 2.000 tekrar, seed 42,
  %2,5–%97,5 yüzdelikleri. İkili farklarda aynı gruplar birlikte örneklenir.

Alt örneklemlerde grup başına bir soru bulunur. Bootstrap, örneklem seçimi
veya eğitim verisi sızıntısının sorunlarını ortadan kaldırmaz.

## Modeller ve çalışma koşulları

| Model | Erişim | Bilinen üretim koşulları |
| --- | --- | --- |
| Gemma 4 31B | EVREN; `gemma-4-31b`, yanıtta `google/gemma-4-31b` | Temperature 0, thinking kapalı; okuma 128, morfoloji 256 çıktı tokenı |
| Erk-14B Q4_K_M | Yerel llama.cpp; `erk-14b-q4_k_m` | Temperature 0; okuma 128, morfoloji 256 çıktı tokenı |
| Alparslan | AIGENCY, asistan 16 | Sıcaklık ve çıktı token sınırı API üzerinden doğrulanamıyor |

Yerel ortam: 16 GB RAM, GTX 1650 4 GB VRAM, llama.cpp b11960
(`8642541b2`), 10 GPU katmanı, 2.048 bağlam, tek paralel istek.
GGUF revision'ı `d6aab6e4bd2d84320aba19a6ebc6aa689c820899`;
dosya ve düzeltilmiş şablonun SHA-256 değerleri koşu özetlerinde bulunur.
Şablondaki iki geçersiz kaçış ifadesinin düzeltilmesi ayrıca belgelenmiştir.

Erk-32B erişimi ve Erk-Linear donanım gereksinimleri nedeniyle, kullanıcının
aktardığı mentör yönlendirmesiyle erişilebilir bu üç model seçildi; Q4 kabulü
de aynı şekilde aktarıldı. Alparslan'ın temel ağırlık kimliği doğrulanmadı.
Uzak modellerin ağırlık revision'ı/hassasiyeti bilinmiyor. Aynı değerlendirme
yöntemi kullanılması, bütün sunucu ve model koşullarının eşit olduğu anlamına gelmez.

## Sonuçlar

Her satır 100 sorudur. “Yanlış”, seçim çıkarılabilen fakat yanlış olan
cevaptır; “çıkarılamayan” ayrı gösterilir. Yüzdeler yuvarlanmıştır.

| Set | Model / koşu | Doğru | Yanlış | Çıkarılamayan | Seçim doğruluğu | %95 aralık | Katı biçim uyumu |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: |
| Belebele | Gemma / 18 | 93 | 5 | 2 | %93 | %87–98 | %98 |
| Belebele | Erk Q4 / 19 | 88 | 11 | 1 | %88 | %81–94 | %0 |
| Belebele | Alparslan / 20 | 88 | 9 | 3 | %88 | %81–94 | %97 |
| TurkMorfBench | Gemma / 21 | 87 | 13 | 0 | %87 | %80–93 | %100 |
| TurkMorfBench | Erk Q4 / 22 | 60 | 27 | 13 | %60 | %50–69 | %0 |
| TurkMorfBench | Alparslan / 23 | 90 | 10 | 0 | %90 | %84–95 | %100 |

Yerel Erk'in katı biçim uyumu %0 olmasına rağmen bazı yanıtlarından doğru
seçim çıkarılabilmiştir. Bu iki sayı farklı davranışları ölçer; %0 biçim
uyumundan modelin hiçbir soruyu anlamadığı sonucu çıkarılamaz. Morfolojide
13 yanıtın seçimi çıkarılamadığı için %60 puan, yalnızca dil bilgisi
yeterliğinin ayrıştırılmış ölçüsü değildir.

## Eşli model farkları

Farklar aşağıda yazan yöndedir ve **yüzde puan** cinsindendir.
Aralıklar çoklu karşılaştırma için düzeltilmemiştir.

| Set | Farkın yönü | Gözlenen fark | %95 eşli bootstrap aralığı |
| --- | --- | ---: | --- |
| Belebele | Erk − Gemma | −5 | −12 ile +2 |
| Belebele | Alparslan − Gemma | −5 | −11 ile +1 |
| Belebele | Alparslan − Erk | 0 | −7 ile +8 |
| TurkMorfBench | Erk − Gemma | −27 | −39 ile −16 |
| TurkMorfBench | Alparslan − Gemma | +3 | −4 ile +11 |
| TurkMorfBench | Alparslan − Erk | +30 | +20 ile +40,03 |

Belebele'de bütün eşli aralıklar sıfırı içerir; bu örneklemle kesin model
üstünlüğü ileri sürülmez. TurkMorfBench'te Gemma ve Alparslan lehine Erk'e
karşı farkların aralıkları sıfırı içermez. Alparslan ile Gemma arasındaki
farkın yönü belirsizdir. Bunlar kayıtlı çalışma koşulları ve bu altkümeler
için bulgulardır; genel model sıralaması değildir.

## Süre, token ve kredi

| Koşu | Ortalama kayıtlı çağrı (s) | Başlangıç–bitiş süresi (s) | Bildirilen toplam token |
| --- | ---: | ---: | ---: |
| 18 — Gemma, Belebele | 0,66 | 67,98 | 25.423 |
| 19 — Erk, Belebele | 16,12 | 1.615,71 | 48.738 |
| 20 — Alparslan, Belebele | 4,84 | 487,75 | Bildirilmedi |
| 21 — Gemma, morfoloji | 1,11 | 117,30 | 11.026 |
| 22 — Erk, morfoloji | 37,06 | 3.709,98 | 38.106 |
| 23 — Alparslan, morfoloji | 2,57 | 1.138,89 | Bildirilmedi |

Ortalama, kaydedilen 100 yanıtın istemci sürelerinden hesaplanır; başarısız
çağrıları kapsamaz. Başlangıç–bitiş süresi kesinti ve elle kurtarma bekleyişini
de içerir. Özellikle Koşu 23'te bu nedenle iki ölçü birbirinden uzaktır.
Token toplamları sağlayıcı/yerel sunucunun bildirimidir; tokenizer ve sohbet
sarmalayıcıları farklı olduğundan eşdeğer iş veya doğrudan maliyet değildir.

AIGENCY'de Koşu 20 için gözlenen bakiye azalması 21.590, Koşu 23 için
11.064; toplam 32.654 kredidir. Son bakiye 53.154'tür. Bu, başlangıç/bitiş
gözlemidir; başka hesap kullanımının dışlanması ayrıca kanıtlanmadığından
kesin tarife veya her yeni koşu için maliyet tahmini sayılmaz. EVREN/yerel
çalışma için bu raporda parasal maliyet hesaplanmamıştır.

Bu koşullarda yerel Erk'in çağrıları daha uzun sürmüştür. Donanım, çıktı
uzunluğu, sunucu yükü ve sarmalayıcı etkileri ayrıştırılmadığı için farkın
tek nedeninin model mimarisi olduğu söylenemez.

## Hatalar ve kurtarma bulguları

- Gemma Koşu 18'de bir yanıt token sınırında kesildi; metin saklanıp aynı
  kuralla puanlandı. AIGENCY bitiş nedeni bildirmediği için orada kesilme
  sayısı “bilinen sıfır” olarak yorumlanmaz.
- Alparslan Koşu 20'de üç yanıt seçenek yerine `.png` dosya kimliği döndürdü.
  Yanıtlar korunup sıfır puan aldı; olumlu cevap gelene kadar yeniden sorulmadı.
- Koşu 23, 52 kayıttan sonra bağlantı hatasıyla durdu. Worker otomatik
  tekrar yapmadı. Kayıtlı incelemeye göre sağlayıcıdaki 52 sohbet yerel
  yanıtlarla eşleşti ve hata penceresinde ek sohbet bulunmadı. Açık onayla
  yalnızca belirsiz soru bir kez yeniden gönderildi; kayıtlı cevaplar kullanıldı.

## Yorum sınırları

Final ayrıştırıcı ve kesilme politikası önceki denemeler görüldükten sonra
geliştirildi. Eski kayıtlar değiştirilmedi; ancak aynı altkümede yeni koşu
açılması onu yeniden dokunulmamış bir test kümesine dönüştürmez. Sonuçlar
bağımsız, yeni bir test üzerindeki doğrulamayla aynı güçte sunulmaz.

TurkMorfBench harf seçmeli uyarlaması, resmî aday olasılıkları protokolüyle
eşdeğer değildir; yayımlanmış liderlik tablosu puanlarıyla doğrudan kıyaslanmaz.
Eğitim verisi kapsamı bilinmediğinden bilinen geliştirme gruplarının dışlanması
eğitim sızıntısının bulunmadığını kanıtlamaz. Q4 sonucu tam hassasiyetli Erk
sonucu değildir. Seçim çıkarılamayan yanıtlar ve bilinmeyen uzak ayarlar,
sonuçların yanında değerlendirilmelidir.

## Kanıtlar ve yeniden hesaplama

- [Örneklem manifesti](../config/butceli-olcum-kapsami.json) ve
  [final protokolü](../config/final-olcum-protokolu.json).
- [Ölçüm planı](olcum-plani.md), [yöntem açıklaması](degerlendirme-yontemi.md),
  [yerel çalışma ortamı](yerel-model.md).
- [Sonuç dizini](../results/README.md): Koşu 18–23 için `run_N.csv` ham
  cevap/puan dosyaları ve `run_N_summary.json` ayar/sonuç/kaynak özetleri.
- [Koşu 20 kredi kaydı](../results/run_20_credit.json),
  [Koşu 23 kredi ve kurtarma kaydı](../results/run_23_credit.json),
  [kesinti incelemesi](../results/archive/run_23_failure_analysis.json).

Doğruluk CSV'deki `accuracy` toplamının satır sayısına bölünmesiyle
yeniden hesaplanabilir. Eşli hesapta `source_id` ile iki modelin puanları
eşlenir, manifestin `group_sha256` grupları korunur;
`scoring.py` içindeki `bootstrap_grouped_accuracy_difference_interval`
2.000 tekrar ve seed 42 ile çağrılır. Üstteki altı eşli aralık bu yolla
kayıtlı CSV'lerden yeniden hesaplanarak doğrulandı.

Veritabanı mevcutsa tamamlanan koşu için
`python -m experiments.sonuc_disa_aktar --run-id KOSU_ID` kayıtlı sonuçları
yeniden dışa aktarır; model çağırmaz. Koşu/set kimlikleri bu kurulumun yerel
kimlikleridir. Ham dosyaları korumak isteyen kişi dışa aktarmadan önce kopyalamalıdır.
