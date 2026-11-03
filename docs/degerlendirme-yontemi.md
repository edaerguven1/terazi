# Değerlendirme yöntemi ve ilk bağlantı denemeleri

## Veri kaynağı

Belebele veri setinin Türkçe (tur_Latn) test bölümü kullanıldı.

- Depo: https://huggingface.co/datasets/facebook/belebele
- Sabit sürüm: 7899cdfa4e1e0d733fd77c848e2c273cb1d32be2
- Türkçe bölüm: 900 soru
- Lisans: CC BY-SA 4.0
- Kaynak çalışma: Bandarkar ve diğerleri, “The Belebele Benchmark:
  a Parallel Reading Comprehension Dataset in 122 Language Variants”
  https://aclanthology.org/2024.acl-long.44/

Veriler ortak soru yapısına dönüştürüldü. Rotasyonlu kayıtlarda
seçenek sırası değiştirildi ve bu değişiklik kaynak kimliğine eklendi.

## Model erişimi

AIGENCY üzerinden asistan kimliği 16 kullanıldı.
Yerel model kaydı 4'tür.

Asistanın arkasındaki model ve sürüm doğrulanmadığından sonuçlar
Erk-14B veya Erk-32B sonucu olarak adlandırılmamaktadır.

İstemci temperature veya top-p göndermemektedir.
Sağlayıcıdaki üretim ayarlarının sabitlendiği iddia edilmemektedir.

## İstem ve puanlama

Modele okuma metni, soru ve dört seçenek gönderilir.
Doğru cevap gönderilmez. Yalnızca A–D harflerinden biri istenir.

Yanıtın çevresindeki boşluklar temizlenir ve harf büyütülür.
Tek geçerli harf dışındaki yanıtlar geçersiz sayılır.

- Doğru seçenek: accuracy = 1
- Yanlış veya geçersiz yanıt: accuracy = 0
- Geçerli harf: format_valid = 1
- Ayrıştırılamayan yanıt: format_valid = 0

Geçersiz yanıtlar toplam soru sayısından çıkarılmaz.
Ham model cevabı ayrıca saklanır.

## Rotasyon

Dört seçenek sola 0, 1, 2 ve 3 konum döndürülür.
Doğru seçenek indeksi de aynı dönüşüme göre güncellenir.
Her sıralama ayrı bir model çağrısıdır.

## Güven aralığı

Aynı okuma metnine bağlı sorular birlikte gruplandırılır.
Metin grupları, yerine koyarak 2.000 kez örneklenir.
Her örneklemde toplam doğru / toplam soru oranı hesaplanır.
%2,5 ve %97,5 yüzdelikleri raporlanır. Rastgelelik tohumu 42'dir.

Bootstrap için yeni model çağrısı yapılmaz. Bu aralık model
üretimindeki rastgeleliği veya eğitim verisi sızıntısını ölçmez.

## İlk bağlantı denemeleri

Ana setten, kayıt sırasına göre ilk dört farklı metnin birer
sorusu seçildi. Bu seçim temsili veya rastgele bir örneklem değildir.

| Koşu | Kapsam | Doğru | Geçersiz | Doğruluk |
|------|--------|-------|----------|----------|
| 2 | 4 soru, orijinal sıralama | 4/4 | 0 | %100 |
| 3 | Aynı 4 soru × 4 sıralama | 16/16 | 0 | %100 |

Bu örneklerde sıralamaya bağlı başarı değişimi gözlenmedi.
16 kayıt, 16 bağımsız soru anlamına gelmez.

İki koşuda da bütün puanlar 1 olduğu için bootstrap aralığı
%100–%100 çıktı. Bu sonuç genel başarının kesinlikle %100
olduğunu veya belirsizliğin bulunmadığını göstermez.

CSV çıktıları:
- results/run_2.csv
- results/run_3.csv

## Veri sızıntısı ve sınırlamalar

Soruların modelin eğitiminde bulunup bulunmadığı doğrulanmadı.
Doğru cevap alanı isteme eklenmedi; ancak bu önlem, eğitim
verisindeki olası sızıntıyı ortadan kaldırmaz.

Dört kaynak soru yalnızca bağlantıyı ve puanlama akışını sınar.
Genel model karşılaştırması için yeterli değildir.
Bu sorular geliştirme sırasında incelendiğinden daha kapsamlı
ölçüm için ayrıca önceden belirlenmiş bir örneklem kullanılacaktır.

## 40 soruluk ön ölçüm

Belebele Türkçe bölümünden seed=42 ile 40 farklı metin seçildi;
her metinden bir soru alındı. Geliştirmede kullanılan dört metin
dışlandı. Orijinal seçenek sırası kullanıldı.

- Koşu: 4
- Model kaydı: 4 — AIGENCY asistan 16
- Kıyaslama seti: 9
- Doğru: 33
- Yanlış seçenek: 6
- Geçersiz yanıt: 1
- Doğruluk: %82,5
- %95 metin gruplu bootstrap güven aralığı: %70–%92,5
- CSV: results/run_4.csv
- Önceki bakiye: 95.014
- Sonraki bakiye: 86.983
- Gözlenen net kredi azalması: 8.031

1857 numaralı soruda seçenek yerine görsel oluşturma hatası ve
kredi iadesi bildiren bir mesaj döndü. Yanıt, önceden belirlenen
kurala göre geçersiz sayıldı ve doğruluk hesabında sıfır puanla
tutuldu. Ham yanıt korundu; tekrar çağrı yapılmadı.

Bu mesajın modelden mi, araç yönlendirmesinden mi yoksa başka bir
sağlayıcı katmanından mı kaynaklandığı doğrulanmadı. İadenin
miktarı da ayrıca doğrulanmadı.

Sonuç, bu örneklem ve erişilen asistan için uçtan uca ön ölçümdür.
900 soruluk tam set sonucu veya genel Türkçe başarımı değildir.

## Koşuya bağlı yöntem kaydı

Yeni koşularda istem sürümü, ayrıştırma kuralı, bootstrap tekrar
sayısı ve seed, ilk model çağrısından önce Run.settings içine
kaydedilir. Rapor, bootstrap ayarlarını bu kayıttan okur.
Desteklenmeyen istem veya ayrıştırma sürümüyle çalıştırma reddedilir.

İlk başlangıç zamanı started_at alanında korunur. Normal bitiş
ve yakalanan hatalarda finished_at güncellenir. Ani kapanmada
bitiş zamanı boş kalabilir.

Eski koşuların bilinmeyen ayarları varsayılanlarla doldurulmaz.
Yöntem kaydı olmayan eski koşular için bu raporlama yolu yeni
bir güven aralığı üretmez; mevcut cevaplar ve CSV'ler korunur.

Sürüm etiketlerinin karşılık geldiği kod Git geçmişinde korunmalıdır.
Bu kayıt, sağlayıcıdaki bilinmeyen üretim ayarlarını doğrulamaz.