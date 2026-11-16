# Arka plan koşuları

## Mimari

API ve worker ayrı süreçlerde çalışır.
PostgreSQL'deki `queued` koşular iş kuyruğu olarak kullanılır.

Worker, kendi asistanına uygun koşuyu satır kilidiyle seçer.
Başka bir worker'ın kilitlediği koşuyu `SKIP LOCKED` ile atlar.
Seçim ve `running` durumuna geçiş aynı transaction içinde yapılır.
Model çağrıları sırasında bu transaction açık tutulmaz.

## Çalıştırma

Birinci terminalde API:

```powershell
python -m uvicorn main:app --reload
```

İkinci terminalde tek koşu işlemek için:

```powershell
python worker.py
```

Sürekli kuyruk dinlemek için:

```powershell
python worker.py --watch
```

Sürekli mod, uygun iş bulunmadığında iki saniye bekler.
İşlenmeyen bir hata worker'ı durdurur; hatalar otomatik
yeniden deneme döngüsüne alınmaz.

## API akışı

1. POST /runs: `pending` koşu oluşturur.
2. POST /runs/{id}/enqueue: Koşuyu `queued` yapar.
3. Worker koşuyu alır ve çalıştırır.
4. GET /runs/{id}: Güncel durumu döndürür.
5. GET /runs/{id}/progress: Toplam soru ve kayıtlı cevap sayısını döndürür.

Kayıtlı cevap sayısı, doğru cevap veya puanlaması tamamlanmış
soru sayısı değildir.

## Kontrollü yeniden başlatma

POST /runs/{id}/retry yalnızca `failed` koşuları kabul eder.

Koşuda `processing` veya `uncertain` soru işlemi varsa istek
reddedilir. Bu kayıtlar silinerek otomatik tekrar gönderilmez.

Engelleyici kayıt yoksa koşu yeniden `queued` olur.
Motor mevcut cevapları yeniden modele sormadan puanlar;
cevabı bulunmayan soruları sahiplenme kontrolünden geçirir.

## Kesinti sınırları

Model çağrısı sırasında yakalanan KeyboardInterrupt için soru
`uncertain`, koşu `failed` olarak işaretlenmeye çalışılır.

Elektrik kesilmesi, zorla süreç sonlandırma veya temizleme
işleminin başarısız olması durumunda kayıtlar `running` veya
`processing` kalabilir. Otomatik zaman aşımıyla devralma ve
worker canlılık takibi henüz yoktur.

Çalışan bir koşuyu yalnızca uzun sürdüğü için yeniden kuyruğa
almak güvenli kabul edilmez.

## Doğrulama

- İki ayrı PostgreSQL bağlantısıyla kilitli koşuyu atlama sınandı.
- İşlenmeye başlayan koşunun tekrar seçilmemesi sınandı.
- API üzerinden durum ve cevap ilerlemesi sınandı.
- Sürekli worker'ın yeniden sorgulama ve bekleme davranışı sınandı.
- Kayıtlı cevabın yeniden model çağrısı olmadan puanlanması sınandı.
- Gerçek koşu 5, API'den kuyruğa alınıp ayrı worker ile tamamlandı;
  dört cevabın kaydedildiği ilerleme uç noktasından doğrulandı.

## Geçersiz koşuların yönetimi

Kuyruğa alma ve yeniden kuyruğa alma işlemleri, model bağlantısını
ve soruların çalıştırılabilirliğini ortak doğrulamayla kontrol eder.

Worker'da yapılandırma doğrulaması başarısız olursa koşu `failed`
yapılır ve güvenli açıklama `error_message` alanına kaydedilir.
Bu değişiklik commit edildikten sonra hata dışarı iletilir.

Sürekli worker, RunConfigurationError sonrasında sıradaki işe geçer.
Diğer işlenmeyen hatalar worker'ı durdurmaya devam eder.

## Manuel kurtarma prosedürü

Otomatik devralma yapılmaz. Bakım işleminden önce bütün worker
süreçlerinin durduğu doğrulanmalıdır. `--worker-stopped` bu insan
teyidini belirtir; otomatik canlılık kontrolü değildir.

1. Koşuyu ve inceleme gerektiren soru işlemlerini listele:

```powershell
python -m experiments.kosu_bakim --run-id KOSU_ID
```

2. Worker durmuş fakat koşu `running` kalmışsa gerekçeyle
`failed` olarak işaretle:

```powershell
python -m experiments.kosu_bakim --run-id KOSU_ID --mark-failed --worker-stopped --reason "Kapanma durumu ve inceleme gerekçesi"
```

3. Sağlayıcıdaki çağrı durumunu incele. Seçilen belirsiz işlemin
yeniden gönderilmesine açıkça karar verildiyse:

```powershell
python -m experiments.kosu_bakim --run-id KOSU_ID --release-execution ISLEM_ID --worker-stopped --approve-resend --reason "Sağlayıcı incelemesi ve yeniden gönderim gerekçesi"
```

Bu işlem öncesinde eski kayıt JSON olarak yedeklenir.
Yedek yazılamazsa veritabanı değişikliğine geçilmez.
Cevap ve puan kayıtları silinmez; koşu otomatik başlatılmaz.

4. Koşuyu yeniden listele. Başka engelleyici işlem yoksa ve
yapılandırma geçerliyse mevcut retry uç noktası kullanılabilir.
Worker kayıtlı cevapları tekrar modele göndermeden kullanır.

Önceki çağrının ücretlendirilmediği garanti edilmez.
Yöntemi bilinmeyen eski cevaplara varsayılan yöntem atanmaz.

Yedekler yerel maintenance_backups klasöründedir ve Git dışında
tutulur. Bunlar işlem öncesi görüntülerdir; dosyanın bulunması,
veritabanı değişikliğinin commit edildiğini tek başına kanıtlamaz.