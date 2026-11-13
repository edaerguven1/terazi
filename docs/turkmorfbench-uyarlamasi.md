# TurkMorfBench harf seçmeli uyarlaması

## Kaynak

- Paket: turkmorfbench 3.8.0
- Katman: çekirdek, 1.836 madde
- Kaynak: https://pypi.org/project/turkmorfbench/
- Seçenek dağılımı: 1.323 üçlü, 496 dörtlü, 17 beşli madde.

Kaynak maddeler ve seçenek sıraları değiştirilmedi.
Bütün çekirdek maddeler, dönüştürücünün yapı ve altın cevap
tutarlılığı kontrollerinden geçti. Bu kontrol dilbilimsel
doğruluğun bağımsız doğrulaması değildir.

## Yöntem

Terazi uyarlamasında seçenekler harflerle sunulur.
Modelin verdiği harf, kayıtlı doğru seçeneğin harfiyle karşılaştırılır.
İstemde doğru cevap veya doğru seçenek konumu belirtilmez.

Bu yöntem, paketin log-olasılık temelli birincil protokolünden
farklıdır. Sonuçlar resmî liderlik tablosuyla doğrudan karşılaştırılmaz.

## İlk bağlantı denemesi — 3 Kasım 2026

- Kaynak: turkmorfbench:3.8.0:cekirdek:06e56260f0cb
- Görev: özel ada yönelme hâli eki getirme.
- AIGENCY asistanı: Alparslan, ID 16.
- Altta çalışan model sürümü bu denemede doğrulanmadı.
- Beklenen harf: B.
- Alınan yanıt: B.
- Puan: 1; biçim geçerli.

Tek madde genel başarı ölçümü değildir; güven aralığı hesaplanmadı.

## Mevcut kapsam

Çekirdek katmandaki 14 kategorinin 1.836 maddesi için görev açıklaması
destekleniyor. Kaynak, seçenek sırası ve doğru cevap eşleşmesi bütün
maddelerde çevrimdışı test edildi. Bu, tüm maddelerin modele gönderildiği
veya dilbilimsel altın cevapların bağımsız doğrulandığı anlamına gelmez.

Fiil çekiminde kaynak üreticinin kullandığı birinci tekil kişi belirtilir.
Ek zincirleri, kaynakta tanımlanan çokluk → birinci çoğul kişi iyeliği →
bulunma → -ki → tekrar çokluk → ayrılma → rivayet → ikinci çoğul kişi
sırasının, istenen derinliğe kadar olan bölümünü ister.
Görev açıklamaları altın cevaptan türetilmez.

Morfoloji soruları veritabanına özgün kaynak kayıtlarıyla
yüklenebiliyor. Mevcut kuyruk, worker, cevap kaydı ve puanlama
akışına bağlandı. Güven aralığında gövdeye göre gruplama kullanılıyor.

Önceki 92 özel ad–yönelme maddesinin hazırlık dosyası korunmuştur.
Varsayılan hazırlık komutu bu altkümeyi üretmeye devam eder:

```powershell
python -m experiments.turkmorfbench_hazirla
```

Tam çekirdek set için:

```powershell
python -m experiments.turkmorfbench_hazirla --scope cekirdek
```

Tam hazırlık dosyası `experiments/turkmorfbench_cekirdek_istemleri.json`
içinde kaynak kayıtlarını, istemleri, seçenek harflerini ve beklenen
cevapları içerir. Hazırlık veritabanına veya modele erişmez.

`source_sha256`, sıralı özgün kayıtların; `prompts_sha256` ise sıralı
`source_id`, `prompt`, `labels`, `expected` alanlarının hash'idir.
JSON nesne anahtarları sıralanır; UTF-8, `ensure_ascii=False` ve boşluksuz
ayraçlar kullanılır. Bu değerler dosyanın girintili ham baytlarının hash'i
değildir; satır sonu/girinti değişimleri içeriğin değişmesi sayılmaz.
Dizi ve seçenek sıraları korunur ve hash hesabına dahildir.

2026-11-05 hazırlık değerleri:

- Kaynak: `1823fc44655a98d1ebfafef4cfd3fc4a8dc0bdeb27f47dc1a85500db766ffb6d`
- İstemler: `23b745fa0f747d9d54e81ea4dcecbd98caa91d62750c38b8ffd969d0aff58b9c`

Yükleme betiği dosya hash'lerini, güncel istem üretimini ve mevcut soruları
birlikte doğrular. 2026-11-05 tarihinde tam set uygulama veritabanına
1.836 madde olarak yüklendi; set kimliği bu kurulumda 11'dir.

Yeni panel koşularında `Run.settings` içine `source_sha256`,
`prompts_sha256` ve `question_count` kaydedilir. Doğrudan oluşturulan
koşularda ilk çalıştırmadan önce bağlanır. Worker çalıştırma ve devam
öncesinde güncel veri/istem özetini karşılaştırır; farklılık varsa model
çağrısından önce durur. Bu kontrol Belebele'de de uygulanır.

Hash kaydı olmayan, daha önce başlamış veya cevap içeren koşuya güncel
veriden geçmişi temsil eden bir hash eklenmez; bu koşuda devam reddedilir.
Eski tamamlanmış koşuların raporu okunabilir ve kayıtları değiştirilmez.
Kontrol, başlangıç/devam anındaki durumu doğrular; çalışma sürerken
veritabanına veya kod dosyalarına dışarıdan müdahale edilmemelidir.

Görev açıklamalarının kaynakları:
[ad çekimi](https://github.com/ecloudtechnology/turkmorfbench/blob/main/ad_cekim.py),
[fiil/görev üretimi](https://github.com/ecloudtechnology/turkmorfbench/blob/main/kural_motoru/uret.py),
[yapım ve çatı](https://github.com/ecloudtechnology/turkmorfbench/blob/main/kural_motoru/turetme.py),
[ek zinciri](https://github.com/ecloudtechnology/turkmorfbench/blob/main/kural_motoru/zincir.py).

## Dört maddelik uçtan uca deneme — 3 Kasım 2026

- Kıyaslama seti ID: 10
- Koşu ID: 6
- Model kaydı ID: 4; AIGENCY Alparslan asistanı ID: 16
- Toplam: 4
- Doğru: 2
- Yanlış: 2
- Geçersiz yanıt: 0
- Doğruluk: %50
- %95 gövde gruplu bootstrap güven aralığı: %0–%100
- Bootstrap tekrar sayısı: 2000; seed: 42
- İstem sürümü: morphology-choice-v1
- Ayrıştırma kuralı: single-letter-v1
- Sonuç dosyası: results/archive/run_6.csv

Safalı ve Osanbaşı maddelerinde model, kaynakta beklenen
-ya yerine -ye biçimini seçti. İki seçim de kaynak veride
uyum hata kategorisine karşılık geliyor.

Bu küçük deneme sistem bağlantısını doğrular. Modelin genel
morfoloji başarımı olarak yorumlanamaz ve resmî TurkMorfBench
liderlik tablosuyla doğrudan karşılaştırılamaz.

## Bütçeli final ölçümü — 13 Kasım 2026

Geliştirme gövdeleri dışlanarak seed 42 ile sabitlenen 100 maddelik
altküme, üç modelde ortak `final-choice-v3` yöntemiyle tamamlandı.

- AIGENCY Alparslan, Koşu 23: %90 doğruluk; 90 doğru, 10 yanlış.
- EVREN Gemma, Koşu 21: %87 doğruluk; 87 doğru, 13 yanlış.
- Yerel Erk Q4_K_M, Koşu 22: %60 doğruluk; 60 doğru, 27 yanlış,
  13 seçimi çıkarılamayan yanıt.

Bu sonuçlar 1.836 maddelik çekirdeğin tamamı değil, önceden sabitlenmiş
100 maddelik bütçeli altkümedir. Harf seçmeli uyarlama, resmî aday
olasılığı protokolü veya resmî liderlik tablosu puanı değildir.
