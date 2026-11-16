# Terazi — kurulum, işletim ve devir rehberi

Son güncelleme: 16 Kasım 2026.

Terazi; kayıtlı bir modeli ve soru setini seçerek koşu oluşturur,
kuyrukta çalıştırır, ham cevapları ve yöntem bilgilerini saklar,
puanlar ve kayıtlı koşuları karşılaştırır. Eğitim/fine-tuning,
çok sunuculu dağıtık çalıştırma, kimlik doğrulama ve üretim yayını
bu teslimin kapsamında değildir.

Üç model × iki 100 soruluk altkümenin altı koşusu tamamlanmıştır.
Sonuç ve sınırlamalar [final raporundadır](final-sonuc-raporu.md).
16 Kasım 2026'da mevcut Windows ortamında ayrı boş PostgreSQL veritabanına
kurulum ve ayrı veritabanına yedekten dönüş doğrulandı. Yeni bir bilgisayarda
bağımlılıkların sıfırdan kurulması aynı prova kapsamında sınanmış değildir.
Kanıt: [kurulum ve geri yükleme kaydı](../results/kurulum-provasi.json).

## Önce hangi dosya okunmalı?

| İhtiyaç | Kaynak |
| --- | --- |
| Kurulum ve temel komutlar | [README](../README.md) |
| Mimari ve şema | Bu belgedeki akış ve [veritabanı şeması](veritabani-semasi.md) |
| Ölçüm sonuçları | [Final sonuç raporu](final-sonuc-raporu.md) |
| Yöntem kararları ve kapsam | [Ölçüm planı](olcum-plani.md), [değerlendirme yöntemi](degerlendirme-yontemi.md) |
| Kurtarma prosedürü | [Arka plan koşuları](arka-plan-kosulari.md) |
| Betiklerin hangisinin kullanıldığı | [Betik rehberi](../experiments/README.md) |

## Mimari ve kayıtların görevi

```mermaid
flowchart TD
    P[Panel / static] --> A[FastAPI / main.py]
    A --> DB[(PostgreSQL)]
    DB --> W[worker.py: uygun queued koşuyu seç]
    W --> R[evaluation_runner.py: doğrula ve soruları işle]
    R --> S[evaluation_service.py: soruyu sahiplen]
    S --> DB
    S --> C[Sağlayıcı istemcisi: HTTP çağrısı]
    C --> S
    S --> AN[Ham Answer kaydı ve execution completed]
    AN --> SC[scoring_service.py: puanları kaydet]
    SC --> DB
    DB --> E[evaluation_report / comparison_service]
    E --> A
```

| Dosya / dizin | Sorumluluk |
| --- | --- |
| `models.py`, `database.py` | Tablolar, bağlantı ve oturum üretimi |
| `migrations/` | Alembic şema değişiklikleri; tablo alanı eklemek migration gerektirir |
| `main.py`, `static/` | API şemaları/rotaları ve tarayıcı paneli |
| `worker.py`, `evaluation_runner.py` | Kuyruk seçimi, koşu durumları ve soru döngüsü |
| `run_validation.py`, `benchmark_snapshot.py` | Çalıştırma kuralları, yöntem ve kaynak/istem bütünlüğü |
| `question_prompts.py`, `prompts.py`, `morphology_data.py` | Soru türüne göre istem hazırlama ve kaynak dönüşümü |
| `evaluation_service.py` | İşlem sahiplenme, HTTP öncesi/sonrası ayrı transaction'lar |
| `model_client.py`, `local_model_client.py`, `evren_client.py` | Sağlayıcıya özel HTTP ve yanıt doğrulaması |
| `scoring.py`, `scoring_service.py` | Ayrıştırma, puanlama, bootstrap ve Score kayıtları |
| `evaluation_report.py`, `comparison_service.py`, `final_report.py` | Kayıtlı sonuçlar, eşli farklar ve final panel özeti |
| `config/`, `templates/`, `results/` | Manifestler/ayarlar, şablonlar ve dışa aktarılmış kanıtlar |
| `tests/`, `experiments/` | Otomatik doğrulama ve ayrı çalıştırılan araçlar |

`Model` bağlantı kimliğini, `Benchmark` seti, `Question` soru/doğru cevabı
tutar. `Run` bir model–set çalıştırması ve yöntem ayarlarıdır.
`QuestionExecution` aynı koşu–sorunun tekrar gönderilmesini engelleyen
sahiplenme kaydıdır. `Answer.response_text` ham model cevabıdır;
`Score` doğruluk, biçim ve seçim çıkarılabilirliği puanlarını tutar.
`completed`, soruların doğru cevaplandığını değil işlemin tamamlandığını belirtir.

## Yerel kurulum

Gerekenler: Python 3.12, PostgreSQL ve proje dosyaları.
Komutlar proje kökünde çalıştırılır. Windows PowerShell örneği:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Kopyalama adımı yalnızca `.env` henüz yoksa uygulanır. Gerçek ayarları
`.env` içinde doldurun; örnek parola değerlerini kullanmayın.
PostgreSQL'de uygulama için `terazi`, testler için ayrı `terazi_test`
veritabanlarını oluşturun. `DB_*` ve `TEST_DB_NAME` bunlara karşılık gelmelidir.

```powershell
python -m alembic upgrade head
python -m alembic current
python -m uvicorn main:app --reload
```

Panel: `http://127.0.0.1:8000/`, API belgeleri: `/docs`, sağlık rotası:
`/health`. Sağlık rotasının yanıt vermesi model sunucusunun veya bütün
veritabanı işlemlerinin sağlıklı olduğunu tek başına doğrulamaz.
API'nin açık olması worker'ın da çalıştığı anlamına gelmez.

### Veri ve model kayıtlarını hazırlama

Boş veritabanında kaynak setleri yüklemek için:

```powershell
python -m experiments.belebele_yukle
python -m experiments.turkmorfbench_cekirdek_yukle
```

İlk komut sabit Hugging Face sürümünü indirir; ağ erişimi gerekir.
İkincisi depodaki doğrulanmış çekirdek manifestini kullanır. İkisi de
veritabanına soru yükler, model çağırmaz. Çekirdek manifesti yeniden
üretmek gerekirse sabit paket sürümüyle
`python -m experiments.turkmorfbench_hazirla --scope cekirdek` kullanılır.
Manifestin yeniden üretilmesi dosyayı değiştirir; sıradan kurulum adımı değildir.

İki kaynak yüklendikten sonra depodaki sabit 100+100 altkümeyi oluşturmak için:

```powershell
python -m experiments.butceli_olcum_yukle
```

Bu araç kaynakları numara veya isimle değil kaynak/istem hash'leri ve soru
sayısıyla bulur. Aynı manifestle tekrar çalıştırma soru çoğaltmaz; kaynak
veya mevcut altküme değiştirilmişse üzerine yazmadan durur. Koşu oluşturmaz
ve model çağırmaz. Tarihsel set numaraları manifest dosyalarını birbirine
bağlayan bilgi olarak korunur; yeni veritabanının aynı numaraları alması gerekmez.

Model kaydı `/docs` içindeki `POST /models` ile oluşturulabilir:

| Sağlayıcı | Kayıtta gerekli bağlantı alanları | Worker ortam ayarları |
| --- | --- | --- |
| `aigency` | `provider`, pozitif `assistant_id` | `AIGENCY_BASE_URL`, `AIGENCY_API_TOKEN`, `AIGENCY_ASSISTANT_ID` |
| `llama_cpp` | `provider`, `model_identifier` | `LOCAL_MODEL_BASE_URL`, `LOCAL_MODEL_IDENTIFIER` ve yerel JSON yapılandırması |
| `evren` | `provider`, `model_identifier` | `EVREN_BASE_URL`, `EVREN_API_KEY`, `EVREN_MODEL_IDENTIFIER` |

`name` bütün modellerde gereklidir. Bir set kaydının bulunması içinde
soruların da olduğu anlamına gelmez. Dönen kimlikler yeni kuruluma özeldir;
eski koşu/set numaraları elle varsayılmaz. Bu komutlar soru setlerini yükler;
geçmiş cevapları ve koşuları taşımak için veritabanı yedeği gerekir.

### Yerel model sunucusu

Yerel modele istek gönderen Terazi worker'ı Docker imajına dahildir;
`local` profiliyle `worker-local` servisi olarak çalışır. Modeli çalıştıran
llama-server ve GGUF ağırlık dosyası ise Windows'ta ayrıca hazırlanır ve
başlatılır. Worker, sunucuya `host.docker.internal:8081` üzerinden HTTP
isteği gönderir; GGUF dosyasını kendisi yüklemez. GGUF ve llama.cpp
çalıştırıcısı Git deposunda veya Docker imajında bulunmaz.

Şu örnekte dosya yolları kendi
kurulumunuza göre değiştirilmelidir; komut proje kökünde çalıştırılır:

```powershell
E:\llama.cpp\llama-server.exe -m "E:\Modeller\Erk-14B-Q4_K_M.gguf" -ngl 10 -c 2048 -np 1 --host 127.0.0.1 --port 8081 --jinja --chat-template-file ".\templates\erk14b-fixed.jinja" --alias erk-14b-q4_k_m
```

`config/yerel_erk.json` model, runtime ve şablonun gerçek bilgileriyle
eşleşmelidir. Yükleyici şablon hash'ini doğrular; çalışan sunucunun bütün
parametrelerini her çağrıda otomatik keşfetmez. Model/şablon değişikliğinde
hash'ler ve ayarlar doğrulanır, eski koşunun yöntemi üzerine yazılmaz.
Şablon dosyalarının satır sonlarını değiştirmek hash'i değiştirebilir.
Donanım yetersizse bu komutun başka bilgisayarda aynı şekilde çalışacağı
varsayılmaz; ortam ayrıntıları [yerel model belgesindedir](yerel-model.md).

## Günlük kullanım

1. PostgreSQL ve API'yi açın; yerel model seçilecekse llama-server'ı da açın.
2. Panelde model, soru seti ve üretim yöntemiyle yeni koşu oluşturun.
3. Koşuyu kuyruğa alın. `pending` oluşturulmuş, `queued` çalışmaya kabul
   edilmiş, `running` işlenmekte olan koşudur.
4. Ayrı terminalde aynı sanal ortamla uygun worker'ı çalıştırın:

```powershell
python worker.py --provider aigency
python worker.py --provider llama_cpp
python worker.py --provider evren
```

Bunlar üç alternatif komuttur; seçilen sağlayıcının komutu yeterlidir.
Worker, kimliği eşleşen uygun koşuyu seçer ve tek koşu işledikten sonra çıkar.
Sürekli dinlemek için ilgili komuta `--watch` eklenir. Kuyruğa alma tek
başına çağrı yapmaz; uygun worker çalışıyorsa gerçek çağrılar başlayabilir.

5. Panelden ilerleme ve sonuçları takip edin. Tamamlanmış koşuyu görüntülemek
   yeniden model çağırmaz. CSV ve JSON özeti için:

```powershell
python -m experiments.sonuc_disa_aktar --run-id KOSU_ID
```

Kimliği gerçek sayıyla değiştirin. Dışa aktarma aynı isimli dosyaları
yeniden yazar. Final karşılaştırmalarda aynı soru kapsamı ve yöntem
eşleşmesi aranır; farklı yöntemle yeni ölçüm için yeni koşu oluşturulur.

## Hata ve yarıda kalan iş

HTTP sırasında veritabanı oturumu açık tutulmaz. Sahiplenme önceden
commit edilir; dış serviste gerçekleşmiş olabilecek çağrı DB rollback'i
ile geri alınamaz. Bu nedenle zaman aşımı/belirsiz hata otomatik tekrar edilmez.

İlk inceleme komutu kayıtları listeler:

```powershell
python -m experiments.kosu_bakim --run-id KOSU_ID
```

Süreç aniden kapanırsa `running` / `processing` kalabilir. Önce ilgili
worker süreçleri durdurulur, sağlayıcı geçmişi ve loglar incelenir.
Gerekirse `--mark-failed`; yalnızca yeniden gönderim kararı açıkça verildiyse
`--release-execution` kullanılır. Tam komut ve önkoşullar
[manuel kurtarma prosedüründedir](arka-plan-kosulari.md#manuel-kurtarma-prosedürü).
`--worker-stopped` otomatik süreç kontrolü değildir. İşlem öncesi yedekler
`maintenance_backups/` içindedir. Bu klasör tam veritabanı yedeği değildir.

## Docker yolu ve kalıcılık

`.env` içinde Docker parolasıyla önce ortak hizmetler başlatılır:

```powershell
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 api
```

Compose; PostgreSQL, migration ve API'yi başlatır. Worker için aşağıdaki
profillerden biri seçilir; yalnız o sağlayıcının erişim ayarları gerekir:

```powershell
docker compose --profile aigency up -d --build
docker compose --profile evren up -d --build
docker compose --profile local up -d --build
```

Servis adları sırasıyla `worker`, `worker-evren` ve `worker-local` olur.
Birden fazla profil birlikte seçilebilir. Önceden başlatılmış worker başka
profil seçilince kapanmaz; `docker compose stop worker worker-evren worker-local`
ile durdurulabilir. Eksik veya örnek anahtar değeriyle worker koşu sahiplenmez.
Worker kuyruk bulursa kullanım hakkı tüketebilir. Panel `http://127.0.0.1:8001/`
adresindedir. Veritabanı `terazi_docker`, volume `postgres_data` olur;
yerel `terazi` verileri kendiliğinden aktarılmaz. Final ölçümleri bu boş
veritabanında kendiliğinden görünmez. `migrate` işini bitirince kapanır.

```powershell
docker compose --profile "*" down
```

Bu durdurma volume'ü korur. `down -v` verileri de kaldıracağından normal
durdurma için kullanılmaz. Yerel modelin `127.0.0.1` adresi konteyner içinden
Windows sunucusunu göstermez. `worker-local`, varsayılan olarak
`http://host.docker.internal:8081` kullanır; `.env` içindeki
`DOCKER_LOCAL_MODEL_BASE_URL` ile değiştirilebilir. GGUF ve llama-server
Windows'ta ayrıca hazırlanır/başlatılır; kimlik ve şablon profili eşleşmelidir.
Sağlık kontrolü ve Linux ağ arayüzü notları [README'dedir](../README.md#docker-ile-çalıştırma).

Gerçek PostgreSQL verileri Git'te değildir. Devirde mevcut sonuçların DB'den
görüntülenmesi isteniyorsa yetkili kişiye ayrı, güvenli DB yedeği gerekir.
Yalnız raporlama için `results/` dosyaları model çağırmadan incelenebilir.
API anahtarları, `.env` ve sağlayıcı hesap erişimleri depoyla devredilmez;
devralan kişi kendi yetkili erişimini yapılandırır.

### Mevcut ölçümleri yedekleme ve geri yükleme

PostgreSQL istemci araçları gerekir; bu provada PostgreSQL 18 `pg_dump`
ve `pg_restore` kullanıldı. Windows'ta araçlar PATH'te değilse PostgreSQL
kurulumunun `bin` klasöründeki tam yollar kullanılır. Aşağıdaki örnek,
Docker DB'sinden yerel PostgreSQL'deki **yeni ve boş** bir DB'ye taşır:

```powershell
New-Item -ItemType Directory -Path maintenance_backups -Force
pg_dump -h 127.0.0.1 -p 5433 -U terazi -d terazi_docker -Fc -f maintenance_backups/terazi-devir.dump
createdb -h 127.0.0.1 -p 5432 -U postgres terazi_devralinan
pg_restore -h 127.0.0.1 -p 5432 -U postgres -d terazi_devralinan --no-owner --no-privileges --exit-on-error maintenance_backups/terazi-devir.dump
```

Parolalar araçların isteminde girilir; komut metnine eklenmez. Kaynak/hedef
adres ve kullanıcılar kendi kurulumunuza göre ayarlanır. Yedek dosyası
adı mevcut bir yedeğin üzerine yazmayacak şekilde seçilir. Hedef olarak
mevcut uygulama DB'si kullanılmaz; örnekteki `createdb` aynı isim zaten
varsa başarısız olur ve farklı bir boş hedef seçilmelidir.

Sonrasında API'nin `DB_*` bağlantısı yeni DB'ye yönlendirilir. Önce worker
açmadan kayıtlı sonuçlar ve `/final-report` doğrulanır. Bu projedeki yedeğin
geri yükleme provasında bütün public tabloların satır sayıları ve içerik
SHA-256 değerleri kaynakla eşleşti; final özetinde 6 koşu / 600 cevap bulundu.
Yedekler kullanıcı verisi ve ham cevap içerebilir; Git'e eklenmez ve
devir gerekiyorsa yetkili kişiye ayrı, güvenli kanaldan aktarılır.

## Yeni model veya soru seti ekleme

Desteklenen bir sağlayıcıdaki yeni model için yeni `Model` kaydı ve ona
uygun worker ortam ayarları gerekir. Yerel worker şimdilik tek
`config/yerel_erk.json` profiline bağlıdır; başka GGUF için gerçek dosya,
şablon ve runtime bilgileriyle bu profil de uyarlanmalıdır. Değerlendirme
motorunun baştan yazılması gerekmez.

Yeni bir API sağlayıcısı ise istemci uyarlaması, worker seçimi,
`run_validation.py` eşleşmeleri ve ilgili testleri gerektirir. Panelde
sağlayıcı/yöntem destek denetimleri de gözden geçirilir. Rastgele bir
OpenAI benzeri uç noktanın otomatik desteklendiği iddia edilmez.

Desteklenen okuma/morfoloji yapısında yeni veri için dönüştürücü/yükleyici,
sabit kaynak kimlikleri ve doğrulama gerekir. Yeni bir görev türünde
`question_prompts.py`, doğrulama, puanlama ve bootstrap gruplaması birlikte
tasarlanır. Soru yüklemek için genel bir panel/CSV içe aktarma arayüzü yoktur.
Kayıtlı sonuçların yorumunu değiştiren istem/ayrıştırıcı değişikliği
sürümlenir; eski koşuların ayarları geriye dönük değiştirilmez.

## Test ve teslim kontrolü

```powershell
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
git status --short
```

Testler ayrı `terazi_test` üzerinde migration kullanır ve test verilerini
geri alır; sayaçlar ilerleyebilir. Ağ istemcileri sahte yanıtlarla sınanır;
testin geçmesi gerçek model başarımının kanıtı değildir. Migration zincirini
yeni boş veritabanında ve bütün sistemi temiz bilgisayarda çalıştırma
kontrolü, mevcut DB'de geçen testlerden ayrı tutulmalıdır.

## Kararlar, bilinen eksikler ve sonraki adımlar

- Para harcayan çağrılarda otomatik tekrar yerine kalıcı sahiplenme ve
  elle inceleme seçildi. Otomatik heartbeat/devralma yoktur.
- Ortak serbest üretim, seçim doğruluğu ve katı biçim uyumu ayrı tutuldu.
  Gramer denemeleri arşivdedir; final protokolüyle karıştırılmaz.
- Final kapsamı bütçe/donanımla sınırlandı. Model alternatifleri ve Q4
  kabulü kullanıcı tarafından aktarıldı. 16 Kasım 2026 kullanıcı talimatıyla
  100+100 kapsamının mentör kabulü tamamlanmış esas alınmıştır.
- Final paneli set numarası veya adına bağlı değildir: doğrulanmış
  `config/butceli-olcum-kapsami.json` dosyasındaki kaynak/istem hash'leri ve
  soru sayısını koşu ayarlarıyla ve mevcut soruların içeriğiyle eşleştirir.
  Aynı içerik birden çok set kaydındaysa en çok final sağlayıcısı bulunan
  kayıt, eşitlikte en yeni uygun koşuya sahip kayıt seçilir; farklı set
  kayıtlarının koşuları karıştırılmaz. Manifest eksik/geçersizse numara
  tahmin edilmez ve rapor tamamlanmamış döner. Model hedefleri hâlâ
  üç belirli sağlayıcı/model kimliğidir.
- Örneklem hazırlama ve yükleme araçları da kaynakları içerikle eşleştirir.
  İmzalı manifestlerdeki eski numaralar değiştirilmez. Boş DB provasında
  kaynaklar 1/2, altkümeler 3/4 numaralarını aldı; sabit seçim dosyası
  değiştirilmeden yüklendi ve yeniden üretildi.
- `main.py` büyümüştür; ihtiyaç doğduğunda rotalar ayrılabilir. Devir için
  bütün motoru yeniden düzenlemek veya yeni katmanlar eklemek şart değildir.
- Öncelik sırası: yeni makinede bağımlılık kurulum kontrolü,
  canlı sunum provası. Mevcut ortamda boş DB kurulumu, örneklem taşınabilirliği
  ve yedekten dönüş doğrulandı. Yeni panel
  görselleri, yeni modeller ve yeni ölçümler bunlardan sonra değerlendirilir.

## Canlı gösterim için en kısa sıra

Önce PostgreSQL/API'nin ve gerekiyorsa yerel sunucunun açık olduğunu
doğrulayın. Panelden kayıtlı final sonuçlarını ve bir ham cevap–puan
ilişkisini gösterin. Ardından önceden belirlenmiş küçük bir geliştirme
setiyle koşu oluşturup kuyruğa alın, uygun worker'ı ayrı terminalde
başlatın ve ilerlemeyi izleyin. Final setlerinin tamamını sunum sırasında
yeniden sormayın. Uzak servis yavaşsa kayıtlı CSV/JSON kanıtlarına geçin;
canlı erişim hatasını gizlemek veya aynı isteği körlemesine tekrarlamak gerekmez.
