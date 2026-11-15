# EVREN model bağlantısı ve kaynak ölçümü

EVREN, Terazi'nin üçüncü model sağlayıcısıdır. Hazır sohbet modellerine
API üzerinden erişilir; bu entegrasyon GPU kiralama veya Erk modelini
EVREN'e yükleme işlemi yapmaz.

## Kurulum

`.env` dosyasına kendi anahtarınızı ve sabit model kimliğini ekleyin:

```dotenv
EVREN_BASE_URL=https://evren-llmapi.ssyz.org.tr/v1
EVREN_API_KEY=CHANGE_ME
EVREN_MODEL_IDENTIFIER=gemma-4-31b
```

Gerçek anahtar Git'e veya model kaydına yazılmaz. EVREN sitesindeki kullanım
şartlarını kullanıcı okuyup onaylar; Terazi otomatik kabul göndermez.

Model üretmeden bağlantıyı kontrol etmek için:

```powershell
python -m experiments.evren_baglanti
```

Bu betik yalnızca şart durumunu ve model kartını GET ile sorgular.
Şartlar kabul edilmediğinde model kartı 403 dönebilir.

Tek bir gerçek model çağrısıyla bağlantı denemesi:

```powershell
python -m experiments.evren_tek_soru
```

Bu betik süre, ham cevap, bitiş nedeni ve sağlayıcının token kullanımını
yazdırır; veritabanına kayıt yapmaz. Çağrı kota veya kredi tüketebilir.

## Koşu akışı

Model kaydı örneği (`POST /models`):

```json
{
  "name": "Gemma 4 31B — EVREN",
  "provider": "evren",
  "model_identifier": "gemma-4-31b"
}
```

Panelde bu model ve kıyaslama seti seçilerek serbest üretim koşusu oluşturulur.
Oluşturma ve kuyruğa alma ayrı işlemlerdir. Kuyruğa alınan işi çalıştırmak için:

```powershell
python worker.py --provider evren
```

Sürekli izleme için `--watch` eklenebilir; kuyruktaki uygun işleri otomatik
çalıştırabileceği için çağrı ve tüketim oluşturur. Yerel kurulumda API ve worker
aynı uygulama veritabanına bağlanmalıdır. Kod değiştiğinde `--reload` olmadan
çalışan API ve açık worker süreçleri yeniden başlatılmalıdır.

Worker, hem `provider="evren"` hem `model_identifier` eşleşmesini kontrol eder.
Yerel veya AIGENCY koşuları alınmaz. API anahtarı worker ortamından okunur.
Docker'da `docker compose --profile evren up -d --build` EVREN worker'ını
`worker-evren` servisi olarak başlatır. `.env` içindeki `EVREN_*` ayarları
konteynere iletilir; AIGENCY anahtarı gerekmez. Profilsiz başlatma yalnızca
ortak API/veritabanı hizmetlerini açar.

## Üretim ve kimlik kontrolü

- İstek: `/v1/chat/completions`, `temperature=0`, `thinking=false`,
  `stream=false`. Okuma koşularında `max_tokens=128`, yeni morfoloji
  koşularında `max_tokens=256` kullanılır; istemciye koşuda kayıtlı
  bütçe aktarılır. Doğrudan `ask` çağrısının varsayılanı 128'dir.
- Bu üretim ayarları, sağlayıcı ve istenen model kimliği `Run.settings`
  içinde tutulur. Anahtar saklanmaz.
- `auto` yönlendirmesi reddedilir; aynı koşuda farklı modellere yönlendirme
  değerlendirme modeli gibi sunulmaz.
- Doğrulanmış eşleme: `gemma-4-31b` isteği, `google/gemma-4-31b` yanıtıdır.
  İstemci bu iki kimliği kabul eder. Farklı model kimliği hata verir.
- Ham metin korunur. `finish_reason=stop` normal tamamlanmadır. Boş olmayan
  `finish_reason=length` yanıtı `final-choice-v3` ile ham hâliyle kaydedilir,
  aynı seçim ayrıştırıcısıyla puanlanır ve kesilme metriğine eklenir. Boş,
  eksik, içerik filtresine takılmış veya tanınmayan bitişler hata verir.
  Dört soruluk bağlantı denemesi, 128 token sınırının tüm set için yeterli
  olduğunu kanıtlamaz.
- HTTP 429, `RateLimitError` ile ve varsa `Retry-After` bilgisiyle bildirilir.
  Model çağrıları otomatik tekrarlanmaz. İstek sonrası hata durumunda mevcut
  sahiplenme mekanizması kaydı `uncertain` yapmaya çalışır.
- Normal bitmeyen yanıtlarda güvenli biçimli `finish_reason` değeri hata
  mesajına ve koşunun `error_message` alanına kaydedilir. Satır sonu veya
  beklenmeyen karakter içeren sağlayıcı değerleri aynen günlüğe yazılmaz.
  Bu değişiklik, daha önce kaydedilmemiş bir bitiş nedenini geriye dönük
  olarak geri getiremez.
- EVREN istemcisinin yanıt verisi bekleme sınırı (`read`) 180 saniyedir;
  bağlantı, gönderim ve havuz bekleme sınırları 60 saniye olarak kalır.
  Bu, isteğin toplam süresine konulmuş kesin bir üst sınır değildir.
  Bekleme sınırını artırmak, önceden belirsiz kalmış bir isteği çözmez
  veya otomatik tekrar göndermeye izin vermez.

2026-11-06 tarihinde Koşu 12'nin ilk cevabı yaklaşık 52 saniyede
kaydedildi; ikinci çağrı eski 60 saniyelik okuma sınırında zaman aşımına
uğradı. Koşu `failed`, ikinci işlem `uncertain` olarak kaldı. İlk cevap
korundu. Bu olay üzerine yanıt bekleme sınırı 180 saniyeye çıkarıldı;
değişiklik sırasında model çağrısı veya belirsiz kayıt silme yapılmadı.

Kullanıcı inceleme sonrasında yalnızca işlem 90'ın yeniden gönderimini
onayladı. Bakım betiği işlem öncesi yedek aldı; Koşu 12 yeniden kuyruğa
alındı. İlk kayıtlı cevap tekrar sorulmadı. Yeniden gönderilen ikinci
soru 4,25 saniyede cevaplandı ve kaydedildi.

Aynı koşunun devamında 31 cevap kaydedildikten sonra 32. sorunun
isteği 180 saniyelik okuma sınırında zaman aşımına uğradı. Koşu yine
`failed`; işlem 121 (`question_id=3734`) `uncertain` kaldı. Bu işlem
silinmedi veya tekrar gönderilmedi. Kısmi kayıtlar
`results/run_12_partial.json` dosyasına aktarıldı; bunlar 100 soruluk
tamamlanmış ölçümün sonucu değildir.

Kayıtlı 31 başarılı çağrının ortalama gecikmesi 41,03 saniye,
ortancası 19,01 saniye, en uzunu 133,69 saniyedir. Bu sayılar başarısız
60/180 saniyelik çağrıları ve iki çalıştırma arasındaki kullanıcı
beklemesini içermez. Başarılı cevapların bildirilen toplam kullanımı
7891 tokendır; başarısız/belirsiz çağrıların tüketimi bu toplama dahil
değildir. İstemci gecikmesi ağ ve sağlayıcı beklemesini birlikte
içerdiğinden yalnızca modelin üretim hızı olarak yorumlanamaz.

Olaydan sonraki 2026-11-06 13:16 durum incelemesinde
[EVREN sistem durumu](https://evren.ssyz.org.tr/llm/status) genel
sağlığı iyi, kuyruk/beklemeyi uzun ve `gemma-4-31b` yükünü yoğun
olarak gösterdi. Bu gözlem uzun HTTP beklemeleriyle uyumludur;
geçmiş tekil çağrının gecikmesini ağ/kuyruk/üretim olarak kesin
ayıran bir ölçüm değildir. Ekrandaki yaklaşık 16 token/s değeri,
ilk token sonrasındaki filo istatistiğidir; Terazi'nin uçtan uca
gecikmesiyle aynı ölçü değildir.

Resmî [OpenAPI tanımı](https://evren-llmapi.ssyz.org.tr/openapi.json)
`GET /v1/requests/{request_id}` için istek UUID'si gerektirir ve
yalnızca durum/ücretlendirme metaverisi döndürdüğünü, cevap gövdesini
tekrar sunmadığını belirtir. Zaman aşımına uğrayan çağrının sağlayıcı
UUID'si mevcut kayıtlarda bulunmadığından bu uçla sorgulama yapılamadı.
Toplu kullanım sayacı tekil isteğin başarı durumunun kanıtı sayılmadı.
İşlem 121 serbest bırakılmadı; otomatik tekrar yapılmadı.

### Tamamlanmış Belebele ölçümü: Koşu 18

12 Kasım 2026 tarihinde temiz Koşu 16 ve 17 aynı 46. soruda durdu. Koşu
17'nin güvenli hata kaydı nedeninin `finish_reason=length` olduğunu doğruladı.
İki başarısız koşunun 45 cevabı ve belirsiz işlemleri değiştirilmedi.

Doğru cevap veya kesilmiş metnin içeriği kullanılmadan `final-choice-v3`
protokolü sabitlendi. Boş olmayan `length` yanıtı ham metni ve bitiş nedeniyle
saklanır, diğer cevaplarla aynı `leading-choice-v2` kuralıyla puanlanır ve
kesilme oranında ayrıca gösterilir. Temiz Koşu 18 bu kuralla tamamlandı:

- 100/100 cevap ve 100 tamamlanmış işleme kaydı.
- 93 doğru, 5 yanlış, 2 seçimi çıkarılamayan cevap; doğruluk %93.
- %95 metin gruplu bootstrap aralığı %87-%98.
- Katı tek-harf uyumu %98.
- Bir `length` cevabı (%1); açık başlangıç seçimi bulunmadığı için sıfır puan.
- Süre yaklaşık 67,98 saniye; cevap başına ortalama yaklaşık 0,66 saniye.
- 25.076 giriş, 347 çıkış ve toplam 25.423 bildirilen token.

Ham sonuçlar `results/run_18.csv`, yöntem ve kaynak özeti
`results/run_18_summary.json` dosyasındadır. Koşu 18'in ayarlarında
`response_completion_rule=accept-nonempty-length-v1` kayıtlıdır. Eski Koşu
13 bu alanı taşımadığından sıkı final karşılaştırması için yerel modelin aynı
v3 protokolüyle temiz bir koşusu gerekir.

2026-11-05 bağlantı kontrolünde model kartı hassasiyet bilgisi bildirmedi.
FP16/FP8 veya ağırlık revision'ı doğrulanmış gibi gösterilmez. Uzak sağlayıcının
ağırlıklarını değiştirmediği garanti edilemez.

## Süre ve token kaydı

`answers` tablosunda nullable `latency_seconds`, `usage` ve `finish_reason`
alanları bulunur.
Migration:
`9d62a1b7c430_cevap_sure_ve_token_bilgileri.py`.

- `latency_seconds`, `time.perf_counter()` ile istemcinin `ask` çağrısı
  çevresinde ölçülür. Ağ beklemesi ve yanıt doğrulaması dahildir; soru hazırlama,
  veritabanına kayıt ve puanlama dahil değildir. İlk token gecikmesi değildir.
- EVREN ve yerel istemci, sağlayıcı döndürdüğünde `usage` nesnesini ham cevapla
  birlikte aktarır. AIGENCY bilgi bildirmiyorsa token kaydı boş kalır.
- Cevap metni, süre, kullanım bilgisi ve sahiplenmenin `completed` durumu aynı
  transaction içinde kaydedilir. Başarısız çağrının tüketimi bu cevap tablosunda
  ölçülemez; sağlayıcı kayıtlarından ayrıca incelenmelidir.
- Eski cevaplara ölçüm uydurulmaz. Kayıtlı cevapları yeniden kullanan retry,
  önceki süre/token değerlerini korur; yeniden model çağrısı yapmaz.

`GET /runs/{run_id}/resources` ve panelin koşu ayrıntısı şunları sunar:

- Başlangıç–bitiş farkı: `Run.finished_at - Run.started_at`. Retry öncesi
  duraklamalar dahil olabilir; yalnızca aktif GPU çalışma süresi değildir.
- Ortalama yanıt süresi: süre kaydı bulunan cevapların ortalaması. Kaç cevapta
  ölçüm olduğu ayrıca gösterilir.
- Girdi, çıktı ve toplam token: bütün kayıtlı cevaplarda üç sayaç da geçerli,
  negatif olmayan tamsayı olarak bildirilmişse toplanır. Eksik veya kısmi
  veride toplam `null` olur; sıfır tüketim gösterilmez.
- Ölçüm kapsamı: süre ve tam token bilgisi bulunan cevap sayısı / kayıtlı cevap
  sayısı. Bu kapsam, tamamlanan çağrıların kayıtları içindir.

`usage.evren.credits_held_cr` ayrılan tutardır; kesin harcanan kredi olarak
sunulmaz. `credits_remaining_cr` bakiye bilgisidir, tek çağrının maliyeti değildir.
Token sayısı da farklı modeller arasında doğrudan parasal maliyet değildir.

CSV dışa aktarımı cevap metni ve puanlara ek olarak `finish_reason`, süre ve
token alanlarını içerir. Bu alanlar henüz model karşılaştırma tablosuna
eklenmemiştir; cevap kayıtları ve kaynak bilgileri ucundan da okunabilir.

## Bağlantı denemesi ve yorum sınırı

2026-11-05 tarihinde uygulama veritabanındaki Koşu 11, Belebele'nin dört soruluk
bağlantı setinde Gemma ile serbest üretim yöntemini tamamladı: dört doğru,
sıfır geçersiz cevap. Başlangıç–bitiş süresi yaklaşık 16,35 saniyeydi.
Bu koşu yeni ölçüm alanlarından önce çalıştığı için cevap başına süre ve token
bilgisi kayıtlı değildir. Genel model başarımı veya hız kıyası sayılmaz.

Tüm puanlar aynıysa bootstrap aralığı tek değere daralabilir (ör. %100–%100).
Panel bunun genel başarı hakkında kesinlik göstermediğini belirtir.

## Doğrulama ve kaynak

HTTP istemci testleri sahte yanıtlar kullanır. Entegrasyon testleri ayrı test
veritabanında sağlayıcı izolasyonu, cevap/puan kaydı, üretim ayarları,
belirsiz işlem ve kaynak özeti davranışlarını sınar. Testler gerçek EVREN
çağrısı yapmaz.

- [EVREN modelleri ve API dokümanı](https://evren.ssyz.org.tr/llm/models)
- [EVREN API anahtarları](https://evren.ssyz.org.tr/api-keys)
