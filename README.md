# Terazi

Türkçe dil modellerinin performansını değerlendirmek ve sonuçlarını
karşılaştırmak için geliştirilen bir servis.

## Amaç

Model, kıyaslama seti ve çalıştırma ayarlarını alarak değerlendirme
yapmak; cevapları, puanları ve güven aralıklarını kaydetmek.

## Planlanan özellikler

Üç model × iki bütçeli set için ölçüm sonuçları:
[Final sonuç raporu](docs/final-sonuc-raporu.md).

Projeyi kuracak veya devralacak kişi için:
[Kurulum, işletim ve devir rehberi](docs/devir-rehberi.md).

- Model ve kıyaslama seti kaydı
- Arka planda değerlendirme çalıştırma
- Cevapların puanlanması ve sonuçların saklanması
- Farklı değerlendirme koşularının karşılaştırılması
- Basit bir sonuç paneli

## Kullanılacak teknolojiler

Python 3.12, FastAPI, PostgreSQL, SQLAlchemy, Alembic, pytest,
ruff ve Docker.

## Yerel kurulum

Güncel araçlar ve tarihsel denemelerin ayrımı için
[betik rehberine](experiments/README.md) bakın.

Python 3.12 gereklidir.

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Veritabanı hazırlığı

PostgreSQL sunucusunda `terazi` adlı boş bir veritabanı oluşturun.

`.env.example` dosyasını `.env` adıyla kopyalayın ve bağlantı
bilgilerini kendi ortamınıza göre düzenleyin.

Tabloları oluşturmak için:

```powershell
python -m alembic upgrade head
```

Uygulanan migration sürümünü kontrol etmek için:

```powershell
python -m alembic current
```

Gerçek bağlantı bilgilerini içeren `.env` dosyası Git takibine alınmaz.

## Çalıştırma

```powershell
python -m uvicorn main:app --reload
```

API dokümantasyonu: http://127.0.0.1:8000/docs

Model ve kıyaslama seti kayıtları PostgreSQL’de kalıcı olarak saklanır.
Veritabanı şeması Alembic migration dosyalarıyla yönetilir.

## Testler

PostgreSQL sunucusunda uygulama veritabanından ayrı,
`terazi_test` adlı boş bir veritabanı oluşturun.

`.env` dosyasına şu ayarı ekleyin:

```dotenv
TEST_DB_NAME=terazi_test
```

Sanal ortam aktifken tüm testleri çalıştırın:

```powershell
python -m pytest -v
```

Testler için Uvicorn'un çalışması gerekmez.

Veritabanı kullanan testlerin hazırlığında bağlantının
`terazi_test` olduğu doğrulanır ve Alembic migration'ları
`head` sürümüne uygulanır. Uygulama veritabanı değiştirilmez.

API ve servis testleri ayrı test oturumu kullanır. Her testin
sonunda veri değişiklikleri geri alınır; kimlik sayaçları ilerleyebilir.

Bu hazırlık migration'ları kullanır ancak mevcut veritabanı
zaten güncelse bütün migration zincirinin boş veritabanında
çalıştığını doğrulamaz. Downgrade işlemleri ayrıca test edilmez.

Eski create_all düzeninden geçişte kullanılan
`experiments/test_semasi_baslangic.py` tek seferlik bir araçtır.
Yeni kurulumlarda veya normal test çalıştırmalarında kullanılmaz.

## Kod denetimi ve biçimlendirme

Kod kurallarını kontrol etmek için:

```powershell
python -m ruff check .
```

Biçimlendirmeyi dosyaları değiştirmeden kontrol etmek için:

```powershell
python -m ruff format --check .
```

Biçimlendirmeyi uygulamak için:

```powershell
python -m ruff format .
```

## Tokenizasyon deneyi

Sabit depo sürümleri kullanılarak 15 Türkçe metin,
üç tokenizer ile karşılaştırılır. Dil modeli ağırlıkları yüklenmez.

```powershell
python -m experiments.tokenizasyon
```

İlk çalıştırmada tokenizer dosyalarını indirmek için internet
bağlantısı gerekir.

Ölçüm dosyası:
`experiments/tokenizasyon_sonuclari.csv`

Yöntem, sonuçlar ve sınırlamalar:
[Tokenizasyon karşılaştırması](docs/tokenizasyon-karsilastirmasi.md)

## AIGENCY model erişimi

`.env.example` dosyasındaki AIGENCY alanlarını kendi `.env`
dosyanızda doldurun. Gerçek API anahtarını Git’e eklemeyin.

- `AIGENCY_BASE_URL`: API adresi.
- `AIGENCY_API_TOKEN`: Uygulamaya ait erişim anahtarı.
- `AIGENCY_ASSISTANT_ID`: Kullanılacak asistan kimliği.

İsteklerde `User-Agent: Terazi-Staj/0.1` başlığı gönderilir.
`newChat` çağrısı JSON gövdesi kullanır.

### İlk model çağrısı

```powershell
python -m experiments.aigency_ilk_soru
```

### Cevabı PostgreSQL’e kaydetme denemesi

```powershell
python -m experiments.aigency_cevap_kaydet
```

Bu betik uygulama veritabanında yeni model, kıyaslama seti,
soru ve koşu kayıtları oluşturur. Gerçek model cevabını kaydeder
ve yeni oturumdan geri okur. Her çalıştırma yeni kayıtlar oluşturur.

### Aynı sorunun tekrar gönderilmesini önleme

`ask_and_save_answer(session_factory, client, run_id, question_id)`
cevabın kimliğini (`int`) döndürür. Betik bu akışı kullanır.
Önce `question_executions` tablosunda koşu ve soru için benzersiz
bir `processing` kaydı oluşturulup commit edilir. Sonra oturum
kapatılır ve model çağrılır. Cevap ve `completed` durumu yeni bir
transaction içinde birlikte kaydedilir.

Aynı koşu ve soru için eşzamanlı ikinci istek modele gönderilmez.
Çağrı veya cevap kaydı başarısız olursa işlem `uncertain` olarak
işaretlenir ve otomatik tekrar yapılmaz. Veritabanına erişilemiyorsa
veya süreç aniden kapanırsa kayıt `processing` kalabilir; bu durum
da yeniden çağrıyı engeller. Bu kayıtlar zaman aşımıyla otomatik
silinmez. Tekrar denemeden önce sağlayıcıdaki işlem sonucu ve yerel
kayıtlar incelenmelidir; kredi iadesi veya sağlayıcı tarafında tam
bir kez işleme garantisi verilmez.

Testler gerçek API çağırmadan başarı, hata, transaction geri alma
ve iki ayrı PostgreSQL bağlantısıyla eşzamanlı sahiplenmeyi sınar.

### İstem ve çıktı örnekleri

```powershell
python -m experiments.istem_tasarimi
python -m experiments.yapili_cevap
```

İlk betik zero-shot ve few-shot için iki ayrı çağrı yapar.
İkinci betik JSON biçiminde cevap ister ve modelin ürettiği
metinden `answer` alanını doğrulayarak çıkarır.

Bu betikler gerçek API kullanımı ve kredi tüketimi oluşturabilir.
Yapılı cevap ayrıştırıcısı henüz kayıt servisine bağlı değildir;
kayıt servisi modelin ham cevap metnini saklar.

### Hata ve yeniden deneme davranışı

- Model çağrısında zaman aşımı, HTTP ve yanıt biçimi hataları ele alınır.
- HTTP 429, ayrı hata türüyle bildirilir; varsa Retry-After saklanır.
- Yeni sohbet çağrıları otomatik tekrarlanmaz. Yanıt alınamasa bile
  sunucu işlemi tamamlamış ve kredi tüketmiş olabilir.
- Bakiye sorgusunda bağlantı hataları ve HTTP 502/503/504 için
  en fazla üç deneme yapılır; aralarda 1 ve 2 saniye beklenir.
- Bakiye sorgusunda HTTP 429 ve diğer HTTP hataları otomatik tekrarlanmaz.

### Üretim ayarları sınırlaması

İncelenen resmî API tanımında newChat için temperature,
top_p ve çıktı uzunluğu parametreleri belgelenmiyor.

Bu nedenle mevcut istemci bu ayarları göndermiyor ve
üretim ayarlarının sabitlendiğini iddia etmiyoruz.
Değerlendirmelerde kullanılacak ayarlar sağlayıcıyla
netleştirilmelidir.

## Değerlendirme koşuları

Belebele Türkçe soruları üzerinde çoktan seçmeli değerlendirme
desteklenir. Model yanıtları, doğruluk ve biçim geçerliliği
puanları PostgreSQL'e kaydedilir.

Mevcut bir koşuyu çalıştırmak veya tamamlanmış koşuyu raporlamak:

```powershell
python -m experiments.kosu_calistir --run-id KOSU_ID
```

`KOSU_ID` yerine mevcut koşunun sayısal kimliğini yazın.
Tamamlanmamış koşuda gerçek model çağrıları kredi tüketebilir.
Tamamlanmış koşuda yalnızca kayıtlı sonuçlar okunur.

Sonuçları CSV'ye aktarmak:

```powershell
python -m experiments.sonuc_disa_aktar --run-id KOSU_ID
```

CSV dosyası `results/run_KOSU_ID.csv` yolunda oluşturulur.

Yöntem, veri kaynağı, lisans, örneklem seçimi, seçenek rotasyonu,
bootstrap hesabı ve ilk sonuçlar:
[Değerlendirme yöntemi](docs/degerlendirme-yontemi.md).

Arka plan çalıştırma ve kurtarma sınırları:
[Arka plan koşuları](docs/arka-plan-kosulari.md).

- [Yerel model bağlantı denemesi](docs/yerel-model.md)
- [EVREN model bağlantısı ve süre/token ölçümü](docs/evren-model.md)

## Docker ile çalıştırma

Docker Desktop ve Docker Compose gereklidir.
Docker Desktop’ın Linux motoru çalışıyor olmalıdır.

İlk kurulumda `.env` dosyası yoksa `.env.example` dosyasından oluşturun.
Aşağıdaki ayarları doldurun:

- `DOCKER_DB_PASSWORD`
- `AIGENCY_BASE_URL`
- `AIGENCY_API_TOKEN`
- `AIGENCY_ASSISTANT_ID`

Gerçek parolaları ve API anahtarını Git’e eklemeyin.

### Başlatma

```powershell
docker compose up -d --build
```

Başlatma sırası:

1. PostgreSQL bağlantı kabul etmeye hazır olur.
2. `migrate`, Alembic migration’larını uygular ve başarıyla kapanır.
3. API ve worker başlar.

Adresler:

- Panel: http://127.0.0.1:8001/
- API dokümantasyonu: http://127.0.0.1:8001/docs
- Sağlık kontrolü: http://127.0.0.1:8001/health

Worker kuyruğu izler. Kuyrukta uygun bir koşu bulunduğunda
model çağrıları yapabilir ve AIGENCY kredisi kullanabilir.

### Durum ve loglar

```powershell
docker compose ps
docker compose logs --tail 50 api worker
```

Migration servisi işini tamamladığı için kapanır;
API ve worker gibi sürekli çalışması beklenmez.

Şema uyumunu kontrol etmek için:

```powershell
docker compose exec api python -m alembic check
```

### Veri kalıcılığı ve durdurma

Docker, ayrı `terazi_docker` veritabanını kullanır.
Yerel PostgreSQL kayıtları otomatik aktarılmaz.
İlk kurulumda Docker veritabanı boştur.

Veriler `postgres_data` adlı Docker volume’ünde saklanır.

```powershell
docker compose down
```

Bu komut konteynerleri kaldırır, veri volume’ünü korur.
`docker compose down -v` ise volume’ü ve içindeki verileri de kaldırır.

### Bağımlılıklar

Docker imajı `requirements-runtime.txt` dosyasını kullanır.
Geliştirme, test ve deney bağımlılıkları `requirements.txt`
dosyasında tutulur.
