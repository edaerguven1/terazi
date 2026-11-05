# Yerel Erk-14B bağlantı denemesi

## Amaç

Erk-14B'nin yerel sunucu üzerinden Terazi'nin kuyruk, sahiplenme,
cevap kaydetme ve puanlama akışına bağlanmasını doğrulamak.
Bu çalışma final model başarım değerlendirmesi değildir.

## Çalıştırma ortamı

- Model: ecloudtech/Erk-14B-GGUF
- Dosya: Erk-14B-Q4_K_M.gguf
- Model kimliği: erk-14b-q4_k_m
- Çalıştırıcı: llama.cpp, build 11960, commit 8642541b2
- Donanım: 16 GB RAM, NVIDIA GTX 1650, 4 GB VRAM
- GPU katmanı: 10
- Bağlam uzunluğu: 2048
- Paralel istek: 1
- Temperature: 0
- En fazla üretilen token: 128

Q4_K_M sıkıştırılmış ağırlıklardır. Sonuçlar BF16/F16 ile
aynı çalışma koşulu olarak sunulamaz.

## Koşu 7

- Model kaydı: 5
- Kıyaslama seti: 7, dört soruluk Belebele bağlantı denemesi
- Sohbet şablonu: llama.cpp yerleşik chatml, Jinja etkin
- Durum: completed
- Doğru: 0
- Yanlış biçiminde sınıflanan geçerli cevap: 0
- Geçersiz cevap: 4
- Katı doğruluk: %0
- Geçersiz yanıt oranı: %100

Dört yanıtta da beklenen seçenek harfi bulunuyordu: A, B, C, D.
Ancak cevaplar tek harfle sınırlı değildi; düşünme etiketleri,
seçenek metinleri veya açıklamalar içeriyordu.

single-letter-v1 kuralı yalnızca tek seçenek harfini kabul eder.
Bu nedenle dört cevap da geçersiz sayıldı. Bu sonuç, modelin
dört sorunun içeriğini de yanlış anladığı anlamına gelmez.

Hesaplanan %0–%0 bootstrap aralığı bu küçük örneklemdeki
sıfır puanları yansıtır; genel model başarımını göstermez.

Ham cevaplar: results/run_7.csv

## Özgün şablonla teşhis

Özgün şablonun kaynak sürümü:
8584b14a829d5cc803bc227f44e9012e36e8ad04

Şablondaki iki adet geçersiz \Erk-14B\ ifadesi Erk-14B
olarak düzeltildi. Özgün ve düzeltilmiş kopyalar templates/
klasöründe saklandı.

Düzeltilmiş şablonla soru 1803 yeniden soruldu.
API'nin message.content alanı şöyle döndü:

A) Daha fazla ses çıkarmak için tuşlara daha güçlü basın

Bu yanıtta düşünme etiketleri görünmedi, ancak tek harf
talimatına yine uyulmadı. Şablon düzeltmesi biçim sorununu
tek başına çözmedi.

Bu teşhis çağrısı yeni Answer veya Score kaydı oluşturmadı.
Koşu 7'nin cevapları ve puanları değiştirilmedi.

## Sınırlar

Dört soru genel başarım ölçümü için yeterli değildir.
Biçim sorunu yalnızca Q4 sıkıştırmasına bağlanamaz.
Farklı bir ayrıştırma yöntemi kullanılacaksa ayrıca
sürümlendirilmeli ve karşılaştırılan modellere ortak uygulanmalıdır.

## Few-shot ve kısıtlı üretim geliştirme denemeleri

İki örnekli istem, incelenen soru 1803'teki biçim sorununu gidermedi.
Örneksiz ve iki örnekli çağrılar aynı cevabı verdi:
`A) Daha fazla ses çıkarmak için tuşlara daha güçlü basın`.

`grammar-choice-v1` denemesinde üretim `root ::= [ABCD]` grameriyle
sınırlandırıldı. Değerlendirme kaynaklarından alınmamış 10 sentetik
geliştirme sorusunun tamamı geçerli biçimde ve `stop` bitiş nedeniyle
tamamlandı. 9 cevap doğru, 1 cevap yanlıştı. İstek hatası veya
uzunluk sınırında kesilen cevap görülmedi.

Yanlış yanıt, 14.10'da başlayıp 30 dakika süren yolculuk sorusundaydı:
beklenen `B` (14.40), modelin yanıtı `A` (14.30) oldu.
Terminalde bildirilen, iki ondalığa yuvarlanmış çağrı sürelerinin
toplamı 52,64 saniyedir.

Bu sonuç genel model başarımı veya serbest üretimde talimata uyum
ölçümü değildir. Gramer biçimi sınırlar; doğru seçeneği garanti etmez.
Bu 10 geliştirme sorusu final ölçümünde kullanılmayacaktır.

Sonuç kaydı: [Terminalden aktarılan geliştirme sonuçları](../results/erk_gramer_gelistirme_terminal.json).
Kayıt, kullanıcının paylaştığı terminal çıktısından sonradan aktarıldı;
API yanıtlarının tamamı çağrı sırasında saklanmadı. Denemeler
veritabanında yeni koşu veya cevap oluşturmadı; Koşu 7 değiştirilmedi.

## Koşu 8: panelden başlatılan gramerli bağlantı denemesi

Koşu panelde model, set ve üretim yöntemi seçilerek oluşturuldu;
ayrı bir kullanıcı işlemiyle kuyruğa alındı. Yerel worker dört soruyu
işledi, ham cevapları ve puanları kaydetti. Sonuçlar panelde gösterildi.

- Koşu: 8, model kaydı: 5, kıyaslama seti: 7.
- Model: yerel Erk-14B Q4_K_M.
- Durum: `completed`.
- Üretim yöntemi: `grammar-choice-v1`.
- İstem: `reading-v1`; ayrıştırıcı: `single-letter-v1`.
- İzin verilen harfler soru seçeneklerinden çıkarıldı: `ABCD`.

| Soru | Model cevabı | Beklenen | accuracy | format_valid |
| --- | --- | --- | --- | --- |
| 1803 | A | A | 1 | 1 |
| 1804 | C | B | 0 | 1 |
| 1805 | C | C | 1 | 1 |
| 1806 | C | D | 0 | 1 |

Toplam 4 soruda 2 doğru, 2 yanlış ve 0 geçersiz yanıt elde edildi.
Doğruluk %50, geçersiz yanıt oranı %0 oldu. Panelde, kayıtlı ayarlarla
hesaplanan %95 metin gruplu bootstrap aralığı %0–%100 olarak gösterildi
(2000 tekrar, seed 42). Dört soruluk bu deneme genel model başarımını
göstermez. Gramer biçimi zorladığından `format_valid`, serbest üretimde
talimata uyum başarısı olarak yorumlanamaz.

CSV: [Koşu 8 cevapları ve puanları](../results/run_8.csv).

### Koşuyla birlikte saklanan çalışma bilgileri

Aşağıdaki değerlerin Koşu 8'in `Run.settings` kaydında bulunduğu
veritabanından yalnızca okunarak doğrulandı:

- Model deposu: `ecloudtech/Erk-14B-GGUF`.
- Model revision: `d6aab6e4bd2d84320aba19a6ebc6aa689c820899`.
- Model dosyası: `Erk-14B-Q4_K_M.gguf`; nicemleme: `Q4_K_M`.
- Model SHA-256: `05a06924b410ad79c3f3c8e17092a043980d46726634153e6c77f10dd959bf25`.
- Çalıştırıcı: `llama.cpp-b11960-8642541b2`.
- Temperature: 0; azami token: 128; bağlam uzunluğu: 2048; GPU katmanı: 10.
- Şablon: `templates/erk14b-fixed.jinja`.
- Şablon kaynak revision: `8584b14a829d5cc803bc227f44e9012e36e8ad04`.
- Şablon SHA-256: `626a0fc2b598e40c600654d7296d919ee78337d836d17bf2e8ae5e153143aefd`.

Worker yapılandırma dosyasını ve şablon dosyasının hash'ini doğrular;
bu, çalışan sunucunun bütün parametrelerinin otomatik doğrulandığı
anlamına gelmez. Model dosyasının hash'i ayrıca kontrol edilerek
depo revision'ındaki dosyayla eşleştirilmiştir.

Koşu 7 genel `chatml` şablonu ve serbest üretim, Koşu 8 düzeltilmiş
özgün şablon ve kısıtlı üretim kullanır. İki değişken birden farklı
olduğundan aralarındaki puan farkı yalnızca gramere bağlanamaz.
Eski cevaplar ve puanlar değiştirilmedi; bu bölümü hazırlamak için
yeni model çağrısı yapılmadı.
