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

Özel ad kategorisindeki yönelme görevleri destekleniyor.
Çekirdek veride bu grupta 92 madde bulunuyor.
Diğer kategori ve görevler henüz desteklenmiyor.

Morfoloji soruları veritabanına özgün kaynak kayıtlarıyla
yüklenebiliyor. Mevcut kuyruk, worker, cevap kaydı ve puanlama
akışına bağlandı. Güven aralığında gövdeye göre gruplama kullanılıyor.

92 maddenin tamamı için istemler çevrimdışı hazırlandı;
tamamı modele gönderilmedi.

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
- Sonuç dosyası: results/run_6.csv

Safalı ve Osanbaşı maddelerinde model, kaynakta beklenen
-ya yerine -ye biçimini seçti. İki seçim de kaynak veride
uyum hata kategorisine karşılık geliyor.

Bu küçük deneme sistem bağlantısını doğrular. Modelin genel
morfoloji başarımı olarak yorumlanamaz ve resmî TurkMorfBench
liderlik tablosuyla doğrudan karşılaştırılamaz.