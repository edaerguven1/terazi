# Hafta 11 ölçüm planı

Durum: üç model ve iki set için planlanan altı final protokollü bütçeli
koşu ve final raporu tamamlandı; devir ve sunum hazırlığı sürüyor.
Hazırlanma tarihi: 2026-11-05. Son güncelleme: 2026-11-16.
Bu belge kapsam ve yöntem kararlarını kaydeder.

## Geçerli bütçeli kapsam kararı

2026-11-06 tarihinde kullanıcıyla bütçeye göre model başına 100
Belebele ve 100 TurkMorfBench sorusu seçilmesine karar verildi.
Üç model için hedef 600 çağrı ve altı altküme koşusudur. Tam kaynak
setlerin bütün maddeleri çalıştırılmış gibi raporlanmayacak.
16 Kasım 2026 tarihli kullanıcı talimatıyla bu kapsamın mentör kabulü
tamamlanmış esas alınmıştır. 900 + 1836 sorunun tamamı çalıştırılmış
gibi sunulmaz; örneklem ve yöntem sınırlamaları raporda korunur.

Seçim dosyası: `config/butceli-olcum-kapsami.json`.
Hazırlama komutu:

```powershell
python -m experiments.butceli_olcum_hazirla --size 100 --seed 42
```

- Geliştirmede görülen birebir metin ve gövdeler dışarıda bırakılır.
- Belebele: uygun 444 metin grubundan 100 grup rastgele seçilir;
  her gruptan bir soru seçilir. Soru başına eşit olasılıklı bir
  900 soru örneklemi değildir; farklı metin kapsamı hedeflenir.
- TurkMorfBench: 14 kategoriye büyüklüklerine yaklaşık orantılı
  kota ayrılır, her kategoriye en az bir soru verilir. Kategori
  içinde sabit seed ile seçim yapılır; aynı gövde ikinci kez alınmaz.
- Seçenek sırası korunur. Üç model aynı sabit kaynak kimliklerini
  cevaplar; başarım sonucuna bakılarak soru değiştirilmez.
- Bu seed ile morfoloji örnekleminde 74 üç seçenekli ve 26 dört
  seçenekli madde seçildi; beş seçenekli madde çıkmadı. Dolayısıyla
  bu koşu beş seçenekli sorulardaki başarımı ölçmüş sayılmaz.
- Raporlanan ham doğruluk bu sabit altkümenin puanıdır. Kategori
  başına minimum kota ve metin başına tek soru kararı nedeniyle,
  tam kaynağın ağırlıklı başarı tahmini olarak sunulmaz. Bootstrap
  mevcut seçilmiş grupları yeniden örnekler; seçim yanlılığını veya
  veri sızıntısını ortadan kaldırmaz.

Hazırlama sırasında model çağrısı ve veritabanı değişikliği yapılmadı.
Ardından `python -m experiments.butceli_olcum_yukle` ile ayrı
altkümeler yüklendi: yerel veritabanında Belebele set 12,
TurkMorfBench set 13. Her birinde 100 soru var; yükleme sonrası
istem/kaynak hash'leri seçim dosyasıyla eşleşti. Ana set 6 ve 11
korundu. Set kimlikleri kuruluma özeldir. Yükleyici tek transaction
kullanır; aynı dosyayla tekrar çalıştırma kayıt çoğaltmaz, değişmiş
mevcut altkümeyi üzerine yazmadan reddeder. Yükleme koşu oluşturmaz
ve model çağırmaz. Kapsam kabulü yukarıda belirtilen kullanıcı talimatına
dayanır; raporda ölçülen gerçek soru sayısı açıkça gösterilir.

## Amaç ve teslim

Yönergenin özgün hedefi Erk-14B, Erk-32B ve en az bir karşılaştırma
modeli üzerindedir. Kullanıcının aktardığı mentör yönlendirmesiyle
yerel Q4 kabul edildi; Erk-32B için erişim bulunmadığı ve Erk-Linear
mevcut bilgisayarda uygun olmadığı için aşağıdaki erişilebilir üç
modelle ilerlenir. Bu kapsam değişikliği raporda açıkça belirtilir.
Hedef, en az iki kıyaslama setinde tamamlanmış ölçüm ve sonuç raporu
üretmek. Gerçek yük altında çıkan hataları ve yavaş noktaları
incelemek; puanların hangi koşullarda hesaplandığını göstermek.

Dört soruluk bağlantı koşuları ve 10 sentetik soruluk gramer denemesi
hazırlık çalışmalarıdır; tam koşuların yerine geçmez.

## Modeller

| Hedef | Mevcut durum | Final öncesi netleşecek bilgi |
| --- | --- | --- |
| Erk-14B | Yerel Q4_K_M GGUF çalışıyor; kullanıcı mentörün Q4'ü kabul ettiğini bildirdi; dosya, şablon ve sunucu eşleşti | Serbest üretimin gerçek koşu süresi |
| Alparslan | AIGENCY, asistan 16; bağlantı çalışıyor | Tam koşu için kredi bütçesi; temel ağırlık kimliği doğrulanmış değil |
| Gemma 4 31B | EVREN, `gemma-4-31b`; yanıtta `google/gemma-4-31b`; günlük 15 milyon token hakkı bildiriliyor | Koşu öncesi kota/fiyat yeniden kontrolü; ağırlık revision'ı ve hassasiyeti bildirilmemiş |

AIGENCY'deki bir asistanın adı, temel modelin Erk-14B veya Erk-32B
olduğunu tek başına kanıtlamaz. Eşleme sağlayıcıdan doğrulanmalıdır.
Yerel Q4 sonuçları BF16/F16 sonuçlarıyla aynı çalışma koşulu gibi
sunulmayacaktır.

Yerel çalışma bilgilerinin mevcut kaynağı:
[yerel model yapılandırması](../config/yerel_erk.json).
Model ve şablonun revision ve SHA-256 bilgileri, nicemleme,
çalıştırıcı sürümü, bağlam uzunluğu ve GPU katmanı koşuya kaydedilir.
Uzak modelde erişilemeyen ağırlık veya ayar bilgileri uydurulmaz;
bilinmeyenler ve sağlayıcıdan alınan bilgiler ayrı belirtilir.

## Kıyaslama setlerinin hedef kapsamı

| Set | Sabit kaynak | Hedef kapsam | Şu anki hazırlık |
| --- | --- | --- | --- |
| Belebele Türkçe | `tur_Latn`, revision `7899cdfa4e1e0d733fd77c848e2c273cb1d32be2` | 900 sorudan seçilmiş 100 soru | Kaynak set ve bütçeli seçim dosyası hazır |
| TurkMorfBench harf seçmeli uyarlama | Paket 3.8.0, `cekirdek` katmanı | 1.836 maddeden seçilmiş 100 madde | Bütün görevler destekleniyor; kaynak set ve bütçeli seçim dosyası hazır |

TurkMorfBench çekirdek katmanı, paketin ayrıca sunduğu 466.517
maddelik `tam` katman değildir. Bu planda 1.836 maddelik çekirdek
katman hedeflenir. Harf seçmeli uyarlama, resmî aday olasılığı
protokolüyle veya yayımlanmış liderlik tablosu puanlarıyla aynı
yöntem olarak sunulmayacaktır.

Önceki 92 maddelik özel ad–yönelme hazırlığından çekirdek setin tüm
görevlerine geçildi. İstemler kaynak görev tanımlarına göre hazırlandı;
altın cevaptan talimat türetilmedi. Bütün kayıtların dönüşebilmesi,
bağımsız dilbilimsel doğrulama yapıldığı anlamına gelmez.
Desteklenmeyen görevler sessizce atlanmaz.

Belebele seçenek rotasyonu veya farklı bir Belebele altkümesi,
ikinci bağımsız kıyaslama seti kaynağı sayılmayacaktır.

İlk tam kaynak önerisinin kapsamı şuydu; bütçe kararıyla ertelendi:

- Model başına: 900 + 1.836 = 2.736 soru.
- Toplam: 3 × 2.736 = 8.208 model çağrısı ve altı ana koşu.

Bu eski sayı ek geliştirme denemelerini, seçenek rotasyonu çalışmalarını
ve ayrıca gerekebilecek tekrarlı ölçümleri kapsamaz. Süre veya kredi
yetmediğinde kapsam kendiliğinden daraltılıp tam teslim sayılmaz;
kapsam değişikliği mentörle netleştirilip belgelenir. Geçerli bütçeli
hedef model başına 200, toplam 600 çağrıdır.

## Geliştirme ve değerlendirme ayrımı

Daha önce kullanılan sorular kaynak kimlikleriyle işaretlendi.
Bütçeli altkümeler bu gruplar dışlanarak seçildi. İleride tam
kaynaklar çalıştırılırsa görülen gruplar çıkarılmış ikinci bir özet
aynı cevaplardan hesaplanabilir; bunun için yeni çağrı gerekmez.

2026-11-06 tarihli kapsam sabitlemesinde:

- Belebele'de geliştirmede kullanılan 44 birebir metin grubu var.
  Bu grupların tamamı çıkarıldığında 821 soru ve 444 birebir metin
  grubu kalıyor. Yalnızca soruları değil, aynı metne bağlı soruları
  birlikte ayırmak gerekiyor.
- TurkMorfBench çekirdeğinde 1.753 birebir gövde grubu var.
  Geliştirmede kullanılan dört gövde çıkarıldığında 1.832 madde ve
  1.749 gövde grubu kalıyor.
- 10 sentetik gramer geliştirme sorusu, final setlerine eklenmez.

Bu sayılar kapsamın yerine geçen teslim hedefleri değildir.
Soru listeleri, grup hash'leri, geliştirmede görülme işaretleri ve
setlerin kaynak/istem hash'leri `config/olcum-kapsami.json` içinde
sabitlendi. Yerel veritabanındaki 7, 8, 9 ve 10 numaralı deneme
setleri geliştirme kaynağıdır. Kaydedilmemiş başka denemeleri veya
modelin eğitim verisini bu işaretleme tespit etmez. Birebir metin
eşitliği, anlamsal olarak benzer bütün metinleri tespit etmez;
gruplama kuralının bu sınırı raporda belirtilmelidir.

## Ortak ana ölçüm protokolü

2026-11-06 tarihinde ilk ana protokol şöyle sabitlendi:

1. Üç model için aynı soru kimlikleri, seçenek sırası ve kullanıcı istemleri.
2. Mevcut `reading-v1` ve `morphology-choice-v1` istemleri;
   çekirdek set için doğrulanmış mevcut istem manifesti.
3. Örneksiz, serbest üretim: `free-text-v1`.
4. Ortak ayrıştırma: `single-letter-v1`.
5. Doğruluk ve geçersiz yanıt oranını birlikte raporlama.

Mevcut ayrıştırıcı baş/son boşlukları kaldırır, harfi büyütür ve
yalnızca sorunun izin verdiği tek harfi kabul eder. Geçersiz cevap
doğruluk hesabında sıfır puan alır ve ayrıca geçersiz sayılır.
Bu ana doğruluk, doğru seçeneği bulmayı ve istenen biçimde
yanıtlamayı birlikte ölçer; yalnızca bilgi doğruluğu değildir.

Yerel istemcide temperature 0; okuma koşularında max_tokens 128,
yeni morfoloji koşularında 256 kullanılıyor. EVREN'de de aynı
veri türü bütçeleri uygulanır. Yeni morfoloji profili, 128 tokenlık
kesilme tanılamasından sonra tanımlandı; eski koşular değiştirilmez.
Uzak sağlayıcıda bu ayarların uygulanabildiği doğrulanmadan aynı
oldukları varsayılmaz. Bağlam sınırı, cevap uzunluk sınırı,
şablonlar ve sağlayıcının kontrol edilemeyen sarmalayıcıları
belgelenir. Sıcaklık 0, bütün ortamlarda bit düzeyinde aynı
cevabın garantisi değildir.

Bu kural altında Koşu 13 ve 15'in doğru seçenek harfiyle başlayan,
ancak seçenek metni veya açıklama içeren cevapları geçersiz kaldı.
Katı skor, modelin seçenek bulma başarısı ile tek-harf talimatına
uyumunu tek ölçüde birleştirdi.

### 12 Kasım 2026 final protokol kararı

Projenin ana amacı model seçim başarısını aynı sorular üzerinde
karşılaştırmak olduğundan yeni koşular için `leading-choice-v2`
varsayılanı kabul edildi. Üretim yöntemi bütün sağlayıcılarda ortak
`free-text-v1` olarak kalır; sağlayıcıya özgü gramer ana protokolde
kullanılmaz.

- Ana metrik: bütün soruları paydada tutan `selection_accuracy`.
- `B`, `B)` ve `B. Ankara` gibi baştaki tek ve açık seçim okunur.
- Birden fazla farklı seçenek veya seçenek dışı harf belirsizdir;
  paydada kalır ve sıfır puan alır.
- Seçim çıkarma kuralı doğru cevabı girdi olarak almaz ve açıklamanın
  anlamını yorumlamaz.
- Yalnızca tek harf üretme başarısı `strict_format_valid_rate` ile
  ayrı raporlanır.
- Eski `single-letter-v1` koşuları ve puanları değiştirilmez. Kayıtlı
  ham cevaplar `choice-analysis-v2` ile ayrı, salt-okunur raporlanır.
- Değişikliğin yerel pilot sonuçları görüldükten sonra yapıldığı final
  raporunda açıklanır; kural bundan sonra sonuçlara göre değiştirilmez.

Makinece okunur karar: `config/final-olcum-protokolu.json`.

### Gramerli üretim

`grammar-choice-v1` yerel bağlantıda çalışıyor. Harfler her sorunun
seçenek sayısından (`ABC`, `ABCD` veya `ABCDE`) çıkarılır.

AIGENCY'de aynı yetenek doğrulanmadığından gramerli yerel koşular,
mevcut serbest üretim koşullarıyla aynı yöntem sayılmaz. Bunlar
hazırlık denemeleri olarak ayrı raporlanır; yeni gramer denemesi
ana teslim için gerekli değildir. EVREN'in API tanımı
`response_format` için JSON modu desteği bildirir; bu, aynı tek-harf
gramerinin desteklendiğinin kanıtı değildir. Ana protokolde
sağlayıcıya özgü çıktı kısıtlaması kullanılmaz. Gramer altında
`format_valid`, serbest üretimde talimata uyum başarısı değildir.

Kaynak: [EVREN OpenAPI tanımı](https://evren-llmapi.ssyz.org.tr/openapi.json),
2026-11-06 tarihinde incelendi. Yönerge belirli bir üretim biçimini
zorunlu tutmaz; ortak serbest üretim bu projenin yöntem kararıdır.

## Yöntem kaydı ve karşılaştırma

Her koşuda soru/set sürümü, kullanıcı istemi sürümü, ayrıştırma
kuralı, üretim yöntemi, mevcut üretim ayarları ve bootstrap
ayarları saklanmalıdır. Model ve şablon kimlik bilgileri de
koşuyla ilişkilendirilmelidir. Ham cevaplar korunur.

Karşılaştırma kodunda yöntem ayarları ile model kimliği ayrıldı:

- Eşleşmesi gereken ölçüm kuralları: soru kapsamı ve seçenek
  düzeni, istem sürümü, ayrıştırma, üretim yöntemi, gruplama ve
  istatistik ayarları.
- Kaydedilip farklılıkları gösterilecek bilgiler: model kimliği,
  model hash'i, sağlayıcı, nicemleme, donanım ve çalıştırıcı.
- Doğrulanamayan sağlayıcı koşulları eşit kabul edilmez.

Model hash'lerinin farklı olması tek başına karşılaştırmayı
engellemez; farklı ölçüm protokolleri eşdeğer sayılmaz. Ayrım test
edildi. Kaynak ve istem hash'leri yeni koşularda başlangıçta kaydedilir;
eski koşulara geçmişte bilinmeyen yöntem bilgisi eklenmez.

## İstatistik ve raporlama

- Her model/set için doğru, yanlış, geçersiz ve işlenemeyen kayıtlar.
- Doğruluk ve geçersiz yanıt oranı; kullanılan paydalar açıkça belirtilir.
- Belebele için metin grupları, TurkMorfBench için gövde gruplarıyla
  %95 bootstrap güven aralığı; başlangıç ayarları 2000 tekrar, seed 42.
- Aynı soruları cevaplayan modeller için eşli, aynı grupları birlikte
  yeniden örnekleyen doğruluk farkı ve farkın güven aralığı.
- Tekil güven aralıklarının örtüşmesi, anlamlılık testi sayılmaz.
- Bütün puanlar aynıysa bootstrap aralığı dejenere olabilir; dar
  aralık bütün belirsizliğin yok olduğu şeklinde yorumlanmaz.
- Bootstrap, model çağrısı yapmaz; veri sızıntısını veya koşular
  arası üretim değişkenliğini tespit eden bir yöntem değildir.

Tekil koşular için gruplu aralık ve modeller arasında eşli gruplu
fark aralığı uygulanıp test edildi; karşılaştırma panelinde gösterilir.

## Süre ve kredi planı

Kaydedilen kısa yerel bağlantı koşuları:

| Koşu | Kapsam | Başlangıç/bitiş farkı |
| --- | --- | ---: |
| 8 | Dört Belebele sorusu | 48,36 saniye |
| 9 | Aynı dört Belebele sorusu | 33,02 saniye |
| 10 | Dört özel ad–yönelme maddesi | 18,92 saniye |

Bunlar koşu süresidir; saf model üretim süresi değildir. Dört
kısa sorudan bütün kaynakların süresi kesin hesaplanamaz.
İstem uzunluğu ve işleme süresi de hesaba katılmalıdır.
Çağrı süresi kaydı artık cevap tablosunda vardır; fakat 2026-11-06
incelemesindeki mevcut 11 koşunun cevaplarında bu alan henüz boştur.
Panel ölçülen cevaplarda ortalama ve ölçüm kapsamı gösterir. Yeni
gerçek koşuların sürelerinden ortanca, yüksek yüzdelik ve en uzun
süre de analiz edilebilir; eski kayıtlara süre uydurulmaz.
Koşu 8–10 gramerlidir; süreleri serbest üretime doğrudan taşınamaz.
Veritabanı veya ağın darboğaz olduğu ölçmeden varsayılmayacaktır.

2026-11-06 bakiye sorgusunda AIGENCY bakiyesi 85.808 olarak okundu.
Önceki 40 soruluk dönemde bakiye farkı 8.031 krediydi. Bu fark
tek tek çağrılarla ilişkilendirilmediğinden kesin tarife değildir.
Benzer tüketim varsayımıyla 900 Belebele sorusu yaklaşık 181 bin
kredi gerektirebilir; bu yalnızca erken bütçe uyarısıdır.
TurkMorfBench veya farklı asistanlara aynı maliyet uygulanamaz.
Bu belirsizlik giderilmeden AIGENCY tam kaynak koşusu başlatılmayacaktır.
Bütçeli 200 soruluk altküme için de eski ortalamanın kaba karşılığı
yaklaşık 40.155 kredidir; kesin maliyet veya üst sınır değildir.
Özellikle kısa morfoloji istemlerinin aynı maliyette olması beklenemez.
85.808 bakiyenin yeterli olduğu garanti edilmez; yeni kapsamda
gerçek tüketim izlenerek çalışma planlanacaktır.

Yerel tokenizer ön kontrolü tamamlandı: şablon dahil en uzun istem
Belebele'de 815, TurkMorfBench'te 394 token. 128 çıktı tokenıyla
gereksinimler 943 ve 522; yapılandırılmış bağlam sınırı 2048.
Bu HF tokenizer hesabıdır; çalışan llama.cpp sunucusunun aynı
şablon ve tokenleştirmeyi uyguladığı ayrıca doğrulanacaktır.
Ön rapor: `results/baglam_on_kontrol.json`.

Çalışan sunucu da üretim yapmadan doğrulandı: `/props` üzerinden
model alias'ı, çalıştırıcı sürümü, şablon ve 2048 bağlam; dosya
okunarak model SHA-256 değeri kontrol edildi. Sürecin başlatma
komutunda GPU katmanı 10 ve tek slot ayarı görüldü. Bütün 2.736
istemde `/apply-template` ve `/tokenize` sonuçları HF şablon
çıktısı ve token dizisiyle birebir eşleşti. Taşan kayıt yoktu.
Bu kontrol yanıt üretimini veya süre/maliyet başarımını ölçmez.
Rapor: `results/yerel_sunucu_kontrolu.json`.

### Sağlayıcı bazında bütçe kararı

| Sağlayıcı | 2026-11-06 kontrolü | Karar |
| --- | --- | --- |
| Yerel Erk | Uzak API kredi tüketimi yok; elektrik ve bilgisayar çalışma süresi ölçülmedi | Çalıştırma uyumu doğrulandı; süre tahmini henüz güvenilir değil |
| EVREN Gemma | Model kartında giriş ve çıkış token fiyatı 0 CR, `free_until=2026-12-01`; günlük kalan 15.000.000 token | Güncel bildirime göre ücretsiz dönem içinde bütçe uygun; koşudan önce yeniden sorgulanmalı |
| AIGENCY Alparslan | Bakiye 85.808; önceki 40 soruluk dönemin bakiye farkı 8.031; kesin tarife yok | 2.736 çağrılık tam kapsam için yeterlilik doğrulanmadı; sağlayıcıdan maliyet/kredi teyidi gerekli |

EVREN `/quota?model=gemma-4-31b` yanıtı beş dakikada 2.500.000
token ve anlık model eşzamanlılık payı 4 bildirdi. Mevcut worker
ardışık çalışır. Kredi bakiyesi 0 görünürken model kartında fiyatın
0 olması kaydedildi; günlük hak ile para bakiyesi aynı ölçü değildir.
Erk tokenizer sayıları Gemma'nın token maliyeti veya günlük toplamı
gibi kullanılmayacaktır. Değişebilen kota ve kampanya bilgileri
kalıcı erişim garantisi sayılmaz.

Kaynaklar: [EVREN model kartı](https://evren-llmapi.ssyz.org.tr/v1/models/gemma-4-31b)
ve [kota yanıtı](https://evren-llmapi.ssyz.org.tr/v1/quota?model=gemma-4-31b)
(anahtarlı GET; anahtar rapora yazılmaz).

Süre için henüz kesin bitiş saati verilmeyecek. Yeni serbest üretim
koşularında mevcut cevap başına süre kaydı kullanılacak; önceki
gramerli kısa denemelerden tam set süresi uydurulmayacak.

Final öncesinde:

1. Doğrulanmış her modelin erişim ve ücretlendirme koşullarını belirle.
2. Başlangıç ve bitiş bakiyesini tarih/saat ve koşu kimliğiyle kaydet.
3. Aynı kredi bakiyesini kullanan eşzamanlı işleri maliyet yorumuna kat.
4. Tam kapsam için süre/kredi tahmini ve gerekli ek kaynağı bildir.
5. Yerel çalışma için uyku ayarı, bellek ve bağlam kapasitesini kontrol et.

Modelin tamamını baştan yeniden sormak, yarıda kalan işi kurtarma
yöntemi değildir. Güvenli yeniden denemede kayıtlı cevaplar
kullanılır; belirsiz işlemler inceleme olmadan serbest bırakılmaz.

## Tam koşulardan önce kalan işler

- [x] Erişilebilir üç bağlantı denendi; bildirilmeyen uzak model sürümleri bilinmiyor olarak kaydedildi.
- [x] Kullanıcının aktardığı mentör yönlendirmesiyle yerel Q4 kabulü netleşti.
- [x] Ortak ana protokol ve sağlayıcı sınırlamaları sabitlendi.
- [x] TurkMorfBench çekirdek setinin görev istemleri kaynağa göre tamamlandı.
- [x] TurkMorfBench manifesti ile kaynak, istem, seçenek ve doğru cevap kayıt tutarlılığı doğrulandı.
- [x] Set manifestleri, veri hash'leri ve bilinen geliştirme grupları sabitlendi.
- [x] HF tokenizer ile bütün istemlerin bağlam ön kontrolü yapıldı.
- [x] Çalışan yerel sunucunun şablonu, model dosyası ve bütün istemlerin token sayımı doğrulandı.
- [x] Karşılaştırmada yöntem/kimlik ayrımı test edildi.
- [x] Eşli gruplu fark ve güven aralığı hesabı test edildi.
- [x] EVREN güncel fiyatı ve kota bilgisi sorgulandı; yerel sunucu uyumu doğrulandı.
- [x] AIGENCY bütçeli kapsamının gerçek kredi tüketimi başlangıç/bitiş bakiyeleriyle ölçüldü.
- [x] Serbest üretim süreleri tamamlanmış koşular üzerinden ölçüldü.

## Bütçeli koşuların durumu

2026-11-13 güncel durum:

| Model | Set | Koşu | Durum |
| --- | --- | --- | --- |
| EVREN Gemma | Belebele bütçeli 100 | 18 | Completed; 93 doğru, 5 yanlış, 2 seçimi çıkarılamayan; 1 boş olmayan `length` cevabı ham kaydedildi |
| Yerel Erk Q4_K_M | Belebele bütçeli 100 | 19 | Completed; 88 doğru, 11 yanlış, 1 seçimi çıkarılamayan; kesilmiş yanıt yok |
| AIGENCY Alparslan | Belebele bütçeli 100 | 20 | Completed; 88 doğru, 9 yanlış, 3 seçimi çıkarılamayan; katı biçim uyumu %97 |
| EVREN Gemma | TurkMorfBench bütçeli 100 | 21 | Completed; 87 doğru, 13 yanlış, 0 seçimi çıkarılamayan; katı biçim uyumu %100 |
| Yerel Erk Q4_K_M | TurkMorfBench bütçeli 100 | 22 | Completed; 60 doğru, 27 yanlış, 13 seçimi çıkarılamayan; katı biçim uyumu %0 |
| AIGENCY Alparslan | TurkMorfBench bütçeli 100 | 23 | Completed; 90 doğru, 10 yanlış, 0 seçimi çıkarılamayan; katı biçim uyumu %100 |

Koşu 13, serbest üretimde seçenek metniyle yanıt verme nedeniyle biçim
uyumu sorununu gösterdi. Bu bulgu saklanır; tamamı geçersiz olan
protokolün puanı bağımsız okuduğunu anlama başarımı olarak sunulmaz.
Gemma'nın Koşu 12, 16 ve 17 kısmi sonuçları tamamlanmış koşuyla
karşılaştırılmaz. Koşu 16 ve 17 aynı 46. soruda token sınırına ulaştı.
Bu bulgu üzerine doğru cevaba bakmadan `final-choice-v3` kuralı önceden
sabitlendi; temiz Koşu 18'de boş olmayan `length` yanıtı ham hâliyle
kaydedilip aynı seçim ayrıştırıcısıyla puanlandı. Ham cevaplar ve yöntem
kayıtları korunur; başarısız koşular geriye dönük değiştirilmedi.

Yerel modelin aynı `response_completion_rule=accept-nonempty-length-v1`
kaydıyla temiz Koşu 19'u tamamlandı. Koşu 18 ve 19 aynı soru, istem,
ayrıştırma ve üretim bütçesiyle doğrudan eşli karşılaştırıldı: Gemma %93,
Erk %88; Erk eksi Gemma farkı -5 yüzde puan ve %95 eşli bootstrap aralığı
-12 ile +2 puandır. Aralık sıfırı içerdiğinden gözlenen Gemma üstünlüğü bu
100 soruluk örneklemde kesinleşmiş sayılmaz. Eski Koşu 13'ün ayarları ve
sonuçları tarihsel kayıt olarak korunur.

AIGENCY Alparslan da temiz Koşu 20'de aynı soru, istem, ayrıştırma ve
serbest üretim yöntemiyle 100 soruyu tamamladı: 88 doğru, 9 yanlış ve
3 seçimi çıkarılamayan yanıt; doğruluk %88, katı tek-harf uyumu %97.
Üç geçersiz yanıt seçenek yerine `.png` dosya kimliği döndürdü; ham
yanıtlar korundu ve tekrar çağrı yapılmadı. Alparslan eksi Gemma farkı
-5 yüzde puan (%95 eşli aralık -11 ile +1), Alparslan eksi Erk farkı
0 puan (%95 eşli aralık -7 ile +8) oldu.

AIGENCY sıcaklık, çıktı token sınırı, finish reason ve token kullanımı
bildirmediğinden bunlar Gemma/Erk ile eşit varsayılmaz. Koşu 20 öncesi
bakiye 85.808, sonrası 64.218; gözlenen net azalma 21.590 kredidir.
Hesapta başka hesap kullanımı olmadığı ayrıca kanıtlanmadığı için bu fark
kesin tarife olarak genellenmez. Kayıt `results/run_20_credit.json` içindedir.

TurkMorfBench final koşuları da aynı 100 soruluk sabit kapsam ve
`final-choice-v3` altında tamamlandı. Alparslan %90, Gemma %87, Erk %60
doğruluk verdi. Eşli farklar: Gemma eksi Erk +27 puan (%95 aralık +16 ile
+39), Alparslan eksi Erk +30 puan (%95 aralık +20 ile yaklaşık +40) ve
Alparslan eksi Gemma +3 puan (%95 aralık -4 ile +11). İlk iki aralık
sıfırı içermez; Alparslan–Gemma aralığı sıfırı içerir.

Koşu 23, 52 cevap sonrasında geçici bağlantı hatasıyla güvenli biçimde
durdu. Sağlayıcının sohbet geçmişindeki 52 kayıt, yerel 52 yanıtla sıra ve
içerik bakımından birebir eşleşti; hata penceresinde 53. sohbet oluşmadı.
Açık kullanıcı onayıyla yalnızca belirsiz soru bir kez yeniden gönderildi
ve koşu 100/100 tamamlandı. Yedek ve inceleme kanıtı korunur. Koşu 23
öncesi bakiye 64.218, tamamlanınca 53.154; gözlenen azalma 11.064 kredidir.
İki AIGENCY final koşusunun toplam gözlenen azalması 32.654 kredidir.

Koşu 13 için sonradan tasarlanan, ayrı `choice-analysis-v1` /
`leading-choice-v1` ilk incelemesi 88 doğru, 11 yanlış ve 1 belirsiz
seçim verdi. Katı biçime uyum %0 olarak kaldı; ana puanlar değişmedi.
12 Kasım kararıyla ortak kural `leading-choice-v2` olarak kod, test ve
protokol dosyasında sabitlendi. Eski inceleme dosyası korunur; v2 raporu
ayrı üretilir ve bütün sağlayıcılara aynı uygulanır.

Üretim sorunu gidermek için gereken küçük denemeler açık amaçla
yapılır; aynı bağlantıyı tekrar tekrar kanıtlayan koşular açılmaz.

İlgili notlar:
[değerlendirme yöntemi](degerlendirme-yontemi.md),
[TurkMorfBench uyarlaması](turkmorfbench-uyarlamasi.md),
[yerel model denemeleri](yerel-model.md).
