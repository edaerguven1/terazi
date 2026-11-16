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

İlk ölçümlerde `single-letter-v1` yalnızca baş/son boşlukları
temizlenmiş tek geçerli harfi kabul etti. 12 Kasım 2026 tarihinde
final karşılaştırma amacı için `leading-choice-v2` protokolüne geçildi.
Yeni kural, tek harfin yanı sıra cevabın en başındaki `B)` veya
`B. Ankara` gibi tek ve açık seçimi okur. Birden fazla farklı seçenek
belirtilirse seçim çıkarılmaz; açıklamanın anlamı yorumlanmaz ve doğru
cevap seçim çıkarma fonksiyonuna verilmez.

- Açık seçim doğruysa: `accuracy = 1`.
- Açık seçim yanlışsa veya çıkarılamıyorsa: `accuracy = 0`.
- Seçim çıkarılabiliyorsa: `selection_extractable = 1`.
- Yalnızca tek harf yazıldıysa: `format_valid = 1`.

Ana metrik bütün soruları paydada tutan seçim doğruluğudur.
Seçimi çıkarılamayan cevaplar sıfır puan alır ve ayrıca raporlanır.
Katı tek-harf uyumu ikincil bir talimat uyumu metriğidir. Ham model
cevabı değiştirilmeden saklanır. Sürüm kararı
`config/final-olcum-protokolu.json` içinde sabitlenmiştir.

### Token sınırında kesilen cevaplar

12 Kasım 2026 tarihinde aynı EVREN Gemma sorusunun iki temiz koşuda da
128 token sınırına ulaştığı, ikinci koşuda kaydedilen
`finish_reason=length` ile doğrulandı. Koşu 16 ve 17 değiştirilmeden
başarısız kanıt olarak korundu.

`final-choice-v3` protokolünde boş olmayan `length` cevabı bir iletişim
hatası sayılmaz: ham metin ve bitiş nedeni saklanır, cevap diğer bütün
yanıtlarla aynı `leading-choice-v2` kuralıyla puanlanır. Açık seçim
çıkarılamıyorsa paydada kalıp sıfır puan alır. Kesilen cevap sayısı ve oranı
ayrı raporlanır. Boş cevap, içerik filtresi, eksik veya tanınmayan bitiş
nedenleri hâlâ hata sayılır. Bu kural doğru cevap bilgisine bakmaz ve aynı
sağlayıcı koşullarına ortak uygulanır.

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
- results/archive/run_2.csv
- results/archive/run_3.csv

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
- CSV: results/archive/run_4.csv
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

## Koşu karşılaştırmasının koşulları

`GET /runs/{first_run_id}/compare/{second_run_id}` iki farklı, tamamlanmış
koşuyu karşılaştırır. Set kimliği ve cevaplanan soru kimlikleri aynı, soru
kapsamı boş olmayan bir kapsam olmalıdır.

Ortak yöntem ayarları eşleşmelidir: istem sürümü, ayrıştırma kuralı,
üretim yöntemi, bootstrap tekrar sayısı, seed ve gruplama. Yeni koşularda
kaynak/istem hash'leri ve soru sayısı da aynı olmalıdır. Bir koşuda hash
kaydı olup diğerinde yoksa veya hash kaydı kısmi ise karşılaştırma reddedilir.

Model kimliği, sağlayıcı, model ağırlığı/revision/hash'i, nicemleme,
çalıştırıcı, bağlam kapasitesi, GPU katmanı ve sohbet şablonu bilgileri
modelin kendi çalışma bilgileridir; farklı olmaları tek başına karşılaştırmayı
engellemez. Bu fark için dağıtım koşulları notu gösterilir. Başka ve henüz
sınıflandırılmamış bir ayar farklıysa sessizce yok sayılmaz.

Sıcaklık, çıktı token sınırı ve düşünme modu iki koşuda da kayıtlıysa
eşleşmelidir. Birinde veya ikisinde bilgi yoksa bu ayarın eşitliği
doğrulanamadığı açıkça belirtilir. Bilinmeyen değer varsayılanla doldurulmaz.
Dolayısıyla sonuçların gösterilebilmesi, koşulların bütünüyle kontrol edildiği
veya farkın yalnızca model ağırlıklarından kaynaklandığı anlamına gelmez.
Serbest üretim ve gramerle sınırlandırılmış üretim aynı yöntem sayılmaz.

İki eski koşuda da veri/istem hash'i bulunmuyorsa kayıtlı sonuçlar sınırlılık
notuyla gösterilebilir; geçmiş veri/istem eşitliği doğrulanmış sayılmaz.
Eski kayıtlarda belirtilmemiş üretim yöntemi mevcut uygulama sözleşmesine
göre `free-text-v1`, belirtilmemiş gruplama `passage` olarak yorumlanır.

API'de `settings` ortak yöntem/üretim ayarlarını, her raporun
`model_settings` alanı kendi modelinin kayıtlı çalışma bilgilerini taşır.
`comparison_notes` panelde tablonun altında gösterilir. Tekil koşuların
aralıklarının örtüşmesi anlamlılık testi sayılmaz.

## Eşli gruplu doğruluk farkı

Karşılaştırma API'si ayrıca `accuracy_difference` ve
`difference_confidence_interval` döndürür. Yön her zaman ikinci koşu eksi
birinci koşudur (`difference_direction="second_minus_first"`). Örneğin
`0.10`, ikinci koşunun doğruluğunun 10 yüzde puan yüksek olmasıdır.

Puanlar sıra numarasına göre değil, soru kimliğiyle eşleştirilir.
Belebele'de birebir aynı okuma metnine, morfolojide birebir aynı gövdeye ait
sorular aynı grupta tutulur. `paired_group_count` kullanılan grup sayısıdır.
En az iki grup gerekir. Bu gruplama yakın kopyaları veya farklı yazımları
otomatik olarak tespit etmez.

Her bootstrap tekrarında gruplar yerine koyarak seçilir. Bir grup
seçildiğinde o gruptaki bütün soruların iki modeldeki puanları birlikte
alınır; modellere ayrı örneklem çekilmez. Fark, seçilen soruların toplam
puan farkının toplam soru sayısına bölünmesiyle bulunur. Böylece farklı
büyüklükteki gruplar eşit soru sayısına sahipmiş gibi ortalanmaz.
Geçersiz yanıtlar doğruluk puanı sıfır olarak hesapta kalır.

Tekrar sayısı ve seed, eşleşmesi gereken kayıtlı koşu ayarlarından okunur.
%95 aralık, bootstrap fark dağılımının %2,5 ve %97,5 yüzdelikleridir;
`statistics.quantiles(..., n=40, method="inclusive")` kullanılır.
API yöntemi `difference_method="paired-grouped-bootstrap-v1"` olarak
belirtir. Yöntem kodunun sürümü Git geçmişinde korunmalıdır.

Bu hesap yalnızca kayıtlı sonuçları kullanır; yeni model çağrısı yapmaz.
Fark aralığı sıfırı içerdiğinde farkın yönü bu örneklemde net değildir;
bu durum modellerin eşit olduğunu kanıtlamaz. Az veya birbirine benzeyen
gruplarda aralık çok geniş olabilir ya da tek değere daralabilir.
Hesap, farklı donanım ve üretim ayarlarını kontrol edilmiş hâle getirmez.
Ayrı bir p-değeri veya çoklu karşılaştırma düzeltmesi üretilmez.

Eşli yeniden örnekleme yaklaşımı için:
[Koehn (2004), Statistical Significance Tests for Machine Translation Evaluation](https://aclanthology.org/W04-3250/).
Terazi bu eşleştirme yaklaşımını kendi metin/gövde grupları ve doğruluk
metriği üzerinde uygular; kaynak çalışmanın BLEU uygulamasıyla aynı ölçüm değildir.

## Final protokol değişikliği ve kayıtlı cevapların analizi

2026-11-06 tarihinde Koşu 13'ün cevap biçimleri görüldükten sonra
`choice-analysis-v1` / `leading-choice-v1` ek incelemesi tanımlandı.
Bu ilk sonuç-sonrası inceleme ve dosyası tarihsel kanıt olarak korunur.

2026-11-12 tarihinde projenin model seçim başarısını sağlayıcılar
arasında ortak biçimde karşılaştırma amacı netleştirildi. Yeni koşuların
varsayılanı `leading-choice-v2`; aynı kuralı kayıtlı eski cevaplara
uygulayan salt-okunur rapor ise `choice-analysis-v2` olarak sürümlendi.
Bu değişikliğin yerel pilot sonuçları görüldükten sonra yapıldığı final
raporunda açıkça belirtilir. Eski `Run.settings`, ham
`Answer.response_text`, `Score.accuracy` ve `Score.format_valid`
kayıtları değiştirilmez.

Yeni kural sağlayıcıdan bağımsızdır ve doğru cevabı seçim çıkarma
fonksiyonuna vermez:

1. Baş/son boşlukları atılmış tek geçerli harf kabul edilir; harf
   büyük/küçük yazılabilir.
2. Yanıtın en başındaki geçerli harf `)` veya `.` ile devam ediyorsa
   kabul edilir. Noktalama sonrasında boşluk veya metin sonu gerekir.
   Örneğin `B) Ankara`, `b. Ankara` ve `B)` okunabilir.
3. Devamında farklı harfli seçenek işaretleri veya virgül, eğik çizgi,
   noktalı virgül, `ve`, `veya`, `ya da` ile bağlanan alternatif
   harfler görülürse seçim çıkarılmaz. Aynı harfin açıklamada tekrar
   belirtilmesi kabul edilir. `A, C, D.` baştan reddedilir.
4. `Cevap: B`, JSON, kod bloğu veya düşünme etiketi içinden harf
   aranmaz. Bu kural doğal dildeki bütün çelişkileri çözmez; açıklama
   metninin anlamsal doğruluğunu veya harfle metnin tutarlılığını
   değerlendiren bir dil modeli değildir.

Seçimi çıkarılamayan cevaplar paydadan çıkarılmaz ve sıfır puan alır.
Seçim doğruluğu, doğru çıkarılmış seçim / bütün sorular olarak hesaplanır.
Katı biçime uyum ayrıca `format_valid` değeriyle gösterilir.
Grup kuralı, bootstrap tekrarı ve seed özgün koşudan alınır.

Çalıştırma:

```powershell
python -m experiments.secim_dogrulugu_incele --run-id 13
```

Betik PostgreSQL transaction'ını salt okunur açar. Tamamlanmamış
koşuyu veya kayıtlı kaynak/istem hash'leriyle eşleşmeyen soruları
reddeder. Model çağrısı yapmaz. Ayrı JSON dosyasında yöntem sürümü,
inceleme kodunun SHA-256 değeri, özgün koşu ayarları, her ham cevap,
çıkarılan harf, eski puan ve yeni inceleme sonucu birlikte tutulur.
Yeni dosya adı `run_KOSU_choice_analysis_v2.json` biçimindedir.

Koşu 13 ek incelemesi: 100 soruda 88 doğru, 11 yanlış, 1 çıkarılamayan
seçim; seçim doğruluğu %88. Özgün katı biçime uyum ve doğruluk %0
olarak kaldı. Bunlar farklı iki ölçüdür; %88 eski panel puanının
düzeltildiği veya resmî Belebele protokolünün uygulandığı anlamına
gelmez. Bulguyu doğrulamak için aynı kural başka sağlayıcılara ve
yeni verilere de değiştirilmeden uygulanmalıdır; yalnızca bu modele
özel olumlu ayrıştırma yapılmaz.

## Final Belebele üçlü karşılaştırması

2026-11-13 tarihinde aynı 100 soruluk bütçeli Belebele anlık görüntüsü
üzerinde final protokollü üç koşu tamamlandı: Gemma Koşu 18, yerel Erk
Koşu 19 ve AIGENCY Alparslan Koşu 20. Üçünde de `free-text-v1`,
`leading-choice-v2`, `accept-nonempty-length-v1`, aynı kaynak/istem
hash'leri ve aynı bootstrap ayarları kullanıldı.

| Model | Doğru | Yanlış | Seçilemeyen | Doğruluk | Katı biçim |
| --- | ---: | ---: | ---: | ---: | ---: |
| EVREN Gemma | 93 | 5 | 2 | %93 | %98 |
| Yerel Erk Q4_K_M | 88 | 11 | 1 | %88 | %0 |
| AIGENCY Alparslan | 88 | 9 | 3 | %88 | %97 |

Gemma ile Alparslan arasındaki eşli fark Alparslan eksi Gemma yönünde
-5 yüzde puan (%95 aralık -11 ile +1); Erk ile Alparslan arasındaki fark
0 puan (%95 aralık -7 ile +8) oldu. İki aralık da sıfırı içerir; bu sonuç
gözlenen sıralamayı verir fakat 100 soruluk örneklemde kesin üstünlük
kanıtı değildir.

AIGENCY çağrıları sıcaklık, çıktı token sınırı, finish reason ve token
kullanımı bildirmez. Bu nedenle ortak değerlendirme yöntemi ve soru kapsamı
eşleşse de üretim koşullarının bütünü eşit kabul edilmez. Koşu 20'de üç
yanıt seçenek harfi yerine `.png` dosya kimliği döndürdü; ham yanıtlar
korundu, sıfır puan aldı ve tekrar çağrı yapılmadı.

## Final TurkMorfBench üçlü karşılaştırması

Aynı 100 soruluk bütçeli TurkMorfBench anlık görüntüsünde Gemma Koşu 21,
yerel Erk Koşu 22 ve AIGENCY Alparslan Koşu 23 tamamlandı. Üç koşuda
`morphology-choice-v1`, `leading-choice-v2`, `free-text-v1`, aynı
kaynak/istem hash'leri ve gövde gruplu bootstrap kullanıldı.

| Model | Doğru | Yanlış | Seçilemeyen | Doğruluk | Katı biçim |
| --- | ---: | ---: | ---: | ---: | ---: |
| AIGENCY Alparslan | 90 | 10 | 0 | %90 | %100 |
| EVREN Gemma | 87 | 13 | 0 | %87 | %100 |
| Yerel Erk Q4_K_M | 60 | 27 | 13 | %60 | %0 |

Eşli farklar Gemma eksi Erk için +27 puan (%95 aralık +16 ile +39),
Alparslan eksi Erk için +30 puan (%95 aralık +20 ile yaklaşık +40) ve
Alparslan eksi Gemma için +3 puandır (%95 aralık -4 ile +11). İlk iki
aralık sıfırı içermez; Alparslan ile Gemma arasındaki farkın yönü bu
100 soruluk örneklemde kesinleşmemiştir.

Gemma ve Erk 256 çıktı tokenı ile temperature 0 kullanırken AIGENCY bu
ayarları ve finish reason bilgisini sağlamaz. Koşu 23'te geçici bağlantı
hatasından sonra sağlayıcı sohbet geçmişi yerel kayıtlarla karşılaştırıldı;
53. sohbet oluşmadığı doğrulandıktan ve açık kullanıcı onayı alındıktan
sonra yalnızca belirsiz soru bir kez yeniden gönderildi. Bakım öncesi kayıt,
sağlayıcı geçmişi özeti ve kredi ölçümü ayrı kanıt dosyalarında korunur.
