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
- Çıktı token bütçesi: okuma koşularında 128; yeni morfoloji koşularında 256.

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

Ham cevaplar: results/archive/run_7.csv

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

Sonuç kaydı: [Terminalden aktarılan geliştirme sonuçları](../results/archive/erk_gramer_gelistirme_terminal.json).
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

CSV: [Koşu 8 cevapları ve puanları](../results/archive/run_8.csv).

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

### Bağlam uzunluğu ön kontrolü

Kayıtlı setler için, model ağırlıklarını yüklemeden kontrol yapılabilir:

```powershell
python -m experiments.baglam_kontrol --benchmark-id 6 --benchmark-id 11 --output results/baglam_on_kontrol.json
```

Set kimlikleri bu veritabanına aittir; başka kurulumda uygun kimlikleri verin.
Betik yalnızca yerel önbellekteki, sürümü sabitlenmiş Erk tokenizer'ını
kullanır. Yapılandırmada hash'i doğrulanan sohbet şablonunu ve üretim
başlangıcını uygular; istem tokenlarına istemcinin 128 tokenlık çıktı
bütçesini ekleyerek 2048 sınırıyla karşılaştırır. Metin kesmez, soru elemez,
model çağrısı veya veritabanı değişikliği yapmaz.

6 Kasım 2026 ön kontrolünde Belebele'nin 900 sorusunda en uzun istem
815, TurkMorfBench çekirdeğinin 1836 maddesinde 394 token bulundu.
Çıktı bütçesiyle birlikte en büyük gereksinimler sırasıyla 943 ve 522
token oldu; bu hesapta sınırı aşan soru yoktu.

Bu ilk sonuç Hugging Face tokenizer'ına dayalı ön kontroldür;
tek başına sunucu yapılandırmasının kanıtı değildir.

Aynı gün çalışan sunucu ayrıca kontrol edildi. Model dosyasının
SHA-256 değeri, model alias'ı, çalıştırıcı sürümü, şablon ve bağlam
boyutu yapılandırmayla eşleşti. Bütün 2736 istemin `/apply-template`
çıktısı ve `/tokenize` token dizisi HF hesabıyla aynıydı; taşma yoktu.
Bu iki uç cevap üretmez. Sonuçlar `results/yerel_sunucu_kontrolu.json`
dosyasına kaydedildi. Doğrulama o andaki sunucu içindir; farklı
komutla yeniden başlatılan sunucuya otomatik olarak genellenmez.

Uçların davranışı için kullanılan sürümün
[llama.cpp sunucu belgesi](https://github.com/ggml-org/llama.cpp/blob/8642541b2/tools/server/README.md)
incelendi.

## Bütçeli Belebele ölçümü: Koşu 13

2026-11-06 tarihinde yerel Erk-14B Q4_K_M, set 12'deki 100 farklı
metinden seçilmiş 100 soruyu `free-text-v1` ile tamamladı. Seçim
`config/butceli-olcum-kapsami.json` içinde sabit; bilinen geliştirme
metinleri dışlandı. Kaynak ve istem hash'leri Gemma için hazırlanan Koşu 12
ve daha sonra tamamlanan Koşu 18 ile aynıdır. Ancak Koşu 18
`response_completion_rule=accept-nonempty-length-v1` kullanırken eski Koşu
13 bu alanı taşımaz; sıkı final karşılaştırması için yerel modelin aynı v3
protokolüyle temiz bir koşusu gerekir.

- Durum: `completed`; 100 cevap ve 100 tamamlanmış soru işlemi.
- `single-letter-v1` sonucu: 0 doğru, 0 geçerli yanlış, 100 geçersiz.
- Doğruluk: %0; geçersiz yanıt oranı: %100.
- Koşu süresi: 1462,65 saniye (yaklaşık 24 dakika 23 saniye).
- Başarılı çağrıların ortalama gecikmesi: 14,61 saniye;
  ortanca: 12,86; en uzun: 45,90 saniye.
- Bildirilen tokenlar: 46.770 girdi, 1.968 çıktı, toplam 48.738.
  100 cevabın tamamında süre ve token bilgisi var.

Yanıtlar yalnızca harf yerine örneğin `B) Başkalarına satmak için gıda
üretmek` biçiminde geldi. 99 yanıt harf ve `)`/`.` ile başlıyor;
bu biçim sayımı anlamsal doğruluk hesabı değildir. Ayrıştırıcı veya
puanlar sonuçlar görüldükten sonra değiştirilmedi. Bu yöntem seçimi
ve biçime uyumu birlikte ölçtüğünden, %0 puan bütün soruların
içeriğinin yanlış anlaşıldığını göstermez; bu kayıtlardan protokol
değiştirilmeden ayrı bir anlamsal başarı puanı çıkarılmadı.

Bootstrap aralığı tüm puanlar sıfır olduğu için %0–%0'a daraldı.
Bu dejenere aralık genel model yeteneğinde kesinlik göstermez.
Sonuçlar bu bütçeli altkümeye ve belirtilen protokole aittir;
900 soruluk tam Belebele veya resmî liderlik tablosu sonucu değildir.

Ham cevaplar: `results/run_13.csv`.
Yöntem, kaynak, süre ve token özeti: `results/run_13_summary.json`.

Ham cevaplar üzerinde sonradan tanımlanan güncel `choice-analysis-v2`
ek incelemesi 88 doğru, 11 yanlış, 1 belirsiz seçim verdi (%88).
Güncel rapor `results/run_13_choice_analysis_v2.json`, ilk geliştirme
sürümünün tarihsel çıktısı ise
`results/archive/run_13_choice_analysis_v1.json` dosyasındadır. Eski
puanlar ve ana ölçüm özeti değiştirilmedi. Yöntem ve sınırlamalar
`docs/degerlendirme-yontemi.md` içinde açıklanır.

## Final protokolle Belebele ölçümü: Koşu 19

2026-11-13 tarihinde aynı model ve aynı 100 soruluk set, Gemma Koşu 18
ile ortak `final-choice-v3` protokolü altında temiz bir koşuda yeniden
çalıştırıldı. İki koşuda da `free-text-v1`, `leading-choice-v2`,
`accept-nonempty-length-v1`, temperature 0 ve 128 çıktı tokenı kullanıldı;
kaynak, istem ve soru kapsamı hash'leri eşleşti.

- Durum: `completed`; 100 cevap, 300 puan ve 100 tamamlanmış soru işlemi.
- Sonuç: 88 doğru, 11 yanlış, 1 seçimi çıkarılamayan; doğruluk %88.
- %95 metin gruplu bootstrap aralığı: %81-%94.
- Katı tek-harf biçim uyumu: 0/100. Yanıtlar çoğunlukla `B) yanıt metni`
  biçiminde olduğundan seçim okunabilir, fakat katı biçim geçerli değildir.
- Bütün yanıtlar `stop` ile tamamlandı; `length`/kesilmiş yanıt yok.
- Koşu süresi: 1615,71 saniye; ortalama çağrı gecikmesi 16,12 saniye.
- Bildirilen tokenlar: 46.770 girdi, 1.968 çıktı, toplam 48.738.

Gemma Koşu 18 %93, Erk Koşu 19 %88 doğruluk verdi. Eşli fark
Erk eksi Gemma yönünde -5 yüzde puandır; %95 eşli gruplu bootstrap
aralığı -12 ile +2 puandır. Aralık sıfırı içerdiği için bu örneklem farkın
yönünü kesinleştirmez ve modellerin eşit olduğunu da kanıtlamaz.

Ham cevaplar: `results/run_19.csv`.
Yöntem, kaynak, süre ve token özeti: `results/run_19_summary.json`.

## TurkMorfBench ölçümünde kesinti: Koşu 14

2026-11-06 tarihinde set 13'teki 100 maddelik bütçeli altküme, aynı
serbest üretim ve 128 çıktı tokenı ayarıyla başlatıldı. Üç cevap
kaydedildikten sonra dördüncü çağrının `finish_reason` değeri `stop`
olmadığı için istemci hata verdi. Koşu `failed`, işlem 225
(`question_id=3806`) `uncertain` kaldı. Üç kayıt korundu; yeniden
gönderim yapılmadı. Kısmi kayıtlar `results/archive/run_14_partial.json`
dosyasındadır; tamamlanmış 100 soruluk ölçüm olarak sunulmaz.

Başarılı ilk iki cevap 112 ve 84 çıktı tokenı kullandı. Bu durum
128 token sınırında kesilmeyi olası kılar; fakat o çağrıda kullanılan istemci
gerçek bitiş nedenini hata mesajına aktarmadığından kesilme kesin
doğrulanamadı. Bu hata zaman aşımıyla aynı olay değildir. Bekleme
süresini artırmak çıktı token sınırını değiştirmez.

Sonraki tanılama düzeltmesiyle yerel istemci hata mesajında bilinen
`finish_reason` değerlerini bildirir. `length` token sınırında
kesilmeyi, eksik değer bildirilmediğini açıkça belirtir; tanınmayan
değerlerin ham içeriği hata mesajına eklenmez. Bu değişiklik önceki
çağrının kaybolan bitiş nedenini geri getirmez. Üretim ayarları,
otomatik tekrar davranışı ve belirsiz kayıtlar değiştirilmedi;
düzeltme sahte HTTP yanıtlarıyla test edildi.

Kullanıcı daha sonra yalnızca dördüncü sorunun bir kez yeniden
gönderilmesini onayladı. İşlem 225 yedeklenip kaldırıldı; üretim
ayarları değiştirilmeden soru 3806 tek başına çağrıldı. Yeni hata
`finish_reason=length` olarak görüldü: 128 token ayarında yanıtın
token sınırında kesildiği bu denemede doğrulandı. Yeni işlem 226
`uncertain` kaldı; koşu hâlâ `failed`, kayıtlı cevap sayısı üç.
Diğer sorular çalıştırılmadı. Kanıt ve ayarlar
`results/archive/run_14_diagnostic.json` dosyasındadır. Bu tanılama, önceki
çağrının kayıp bitiş nedenini geriye dönük olarak kanıtlamaz.

Kullanıcının onayıyla aynı soru bir kez de 256 token sınırıyla,
koşudan ayrı tanılama olarak denendi. Yanıt `stop` ile tamamlandı;
166 çıktı tokenı ve 302 girdi tokenı bildirildi. Süre yaklaşık
69,83 saniyeydi. Ham cevap `B) marazîmde` ile başlayıp açıklamayla
devam etti. Bu soruda 128 token bütçesinin yetersiz, 256'nın yeterli
olduğu gözlendi; bütün set için yeterlilik kanıtı değildir.

Tanılama `results/archive/run_14_256token_diagnostic.json` dosyasına kaydedildi.
Koşu 14'ün 128 token ayarı, üç cevabı, puanları ve belirsiz işlem 226
değiştirilmedi. Tanılama cevabı 128 tokenlık koşunun cevabı gibi
veritabanına yazılmadı. Daha yüksek limitli gerçek ölçüm için ayarlar
önceden kaydedilmeli ve ayrı koşu kullanılmalıdır.

## Yeni morfoloji bütçesi: 256 token

Tanılama sonrasında yeni yerel ve EVREN morfoloji koşularında
`max_tokens=256` varsayılanı tanımlandı. Okuma koşuları ve doğrudan
istemci çağrılarının varsayılanı 128 olarak kaldı. AIGENCY'de çıktı
sınırı kontrol edilemediğinden 256 uygulanmış gibi kaydedilmez.

`Run.settings.max_tokens`, soru hazırlanırken `PreparedQuestion`
içine alınır ve HTTP isteğine aktarılır. Bu aktarım iki sağlayıcı
için sahte HTTP yanıtlarıyla uçtan uca test edildi. Sıfır, negatif,
boolean veya metin türündeki bütçeler istek yapılmadan reddedilir.

Ayrı Koşu 15: model 5, set 13, serbest üretim, 100 soru, 256 çıktı
tokenı; henüz başlamadı (`pending`). Başlamamış kayıtta yeni profil
doğrulandı; Koşu 14'ün ayarları veya üç cevabı taşınmadı/değiştirilmedi.
Yeni varsayılan, başlamış 128 tokenlık morfoloji koşusunun ayarını
geriye dönük değiştirmez. Yeni profille çalışma ayrı koşuda yapılır.

Bütçeli setlerin yeni bağlam ön kontrolünde en uzun okuma istemi
617 token + 128 çıktı = 745, morfoloji istemi 357 + 256 = 613 token
oldu; ikisi de 2048 sınırının altında. Rapor:
`results/butceli_baglam_128_256.json`. Tek sorudaki başarılı tanılama,
bütün yanıtların 256 token içinde biteceğinin garantisi değildir.

## Koşu 15: yerel bellek baskısı sırasında kesinti

256 tokenlık Koşu 15 başlatıldı; 43 cevap normal bitişle kaydedildi.
44. soruda (`question_id=3846`, birleşik isim/yönelme) 180 saniyelik
HTTP zaman aşımı oluştu. Koşu `failed`; işlem 270 `uncertain` kaldı.
Bu hata `length` olarak bildirilmedi. Otomatik tekrar veya kayıt
silme yapılmadı. `results/archive/run_15_partial.json` kısmi cevabı ve ayarları
saklar; 100 soruluk tamamlanmış ölçüm değildir.

Başarılı 43 çağrının ortalama gecikmesi 42,52 saniye, ortancası
43,40 saniye, en uzunu 108,80 saniye; bildirilen toplam kullanım
16.508 tokendır. Başarısız çağrının süresi/tüketimi bu cevap
ortalamalarına ve token toplamına dahil değildir.

Kesinti sonrasındaki Windows ölçümünde 321 MB kullanılabilir bellek,
%93 taahhüt edilmiş bellek kullanımı, 35.921 sayfa/s diskten sayfa
girişi ve 3.470/s sayfa okuma işlemi görüldü. Bu anlık ölçüm belirgin
bellek baskısı/sayfalama gösterir; geçmiş çağrının bütün gecikmesini
kesin açıklamaz. GPU ölçüm anında boşta, 61 dereceydi; bu değerler
yük altındaki geçmiş sıcaklık veya hızın ölçümü değildir. Sunucunun
slot sorgusu da işlem yapmadığını gösterdi.

Kaynak kontrolünde tek bir VS Code sürecinin çalışma kümesi yaklaşık
1,95 GB idi. Kullanıcının açık uygulamaları otomatik kapatılmadı.
Devam etmeden önce gereksiz uygulamalar kapatılıp bellek durumu
iyileştirilmeli; model, şablon ve GPU katmanı ayarları bu koşunun
ortasında değiştirilmemelidir.

### Koşu 15'in tamamlanmış durumu

12 Kasım 2026 durum kontrolünde Koşu 15'in veritabanında `completed`
olduğu, 100 cevap ve 100 tamamlanmış soru işlemi içerdiği doğrulandı.
Önceki `results/archive/run_15_partial.json` kesinti anının tarihsel kaydıdır; final
100 soruluk rapor değildir.

- Katı `single-letter-v1`: 0 doğru, 100 geçersiz.
- Ayrı `choice-analysis-v2` / `leading-choice-v2`: 60 doğru,
  27 yanlış ve 13 seçimi çıkarılamayan cevap; seçim doğruluğu %60.
- %95 gövde gruplu bootstrap aralığı: %50-%69.
- Koşu başlangıç-bitiş süresi: yaklaşık 4.501,37 saniye.
- Başarılı çağrıların ortalama gecikmesi: yaklaşık 35,56 saniye.
- Bildirilen toplam kullanım: 38.106 token.

Eski puanlar ve ham cevaplar değiştirilmedi. V2 raporu
`results/run_15_choice_analysis_v2.json` dosyasındadır.
