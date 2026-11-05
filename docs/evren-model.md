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
Mevcut Docker Compose yapılandırması EVREN worker'ını otomatik başlatmaz.

## Üretim ve kimlik kontrolü

- İstek: `/v1/chat/completions`, `temperature=0`, `thinking=false`,
  `max_tokens=128`, `stream=false`.
- Bu üretim ayarları, sağlayıcı ve istenen model kimliği `Run.settings`
  içinde tutulur. Anahtar saklanmaz.
- `auto` yönlendirmesi reddedilir; aynı koşuda farklı modellere yönlendirme
  değerlendirme modeli gibi sunulmaz.
- Doğrulanmış eşleme: `gemma-4-31b` isteği, `google/gemma-4-31b` yanıtıdır.
  İstemci bu iki kimliği kabul eder. Farklı model kimliği hata verir.
- Ham metin korunur. `finish_reason` yalnızca `stop` ise cevap kabul edilir;
  boş, eksik veya kesilmiş cevaplar hata verir. Dört soruluk bağlantı denemesi,
  128 token sınırının tüm set için yeterli olduğunu kanıtlamaz.
- HTTP 429, `RateLimitError` ile ve varsa `Retry-After` bilgisiyle bildirilir.
  Model çağrıları otomatik tekrarlanmaz. İstek sonrası hata durumunda mevcut
  sahiplenme mekanizması kaydı `uncertain` yapmaya çalışır.

2026-11-05 bağlantı kontrolünde model kartı hassasiyet bilgisi bildirmedi.
FP16/FP8 veya ağırlık revision'ı doğrulanmış gibi gösterilmez. Uzak sağlayıcının
ağırlıklarını değiştirmediği garanti edilemez.

## Süre ve token kaydı

`answers` tablosuna nullable `latency_seconds` ve `usage` alanları eklenmiştir.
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

Süre ve token alanları henüz CSV dışa aktarımına veya model karşılaştırma
tablosuna eklenmemiştir; cevap kayıtları ve kaynak bilgileri ucundan okunabilir.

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
