# Terazi

Türkçe dil modellerinin performansını değerlendirmek ve sonuçlarını
karşılaştırmak için geliştirilen bir servis.

## Amaç

Model, kıyaslama seti ve çalıştırma ayarlarını alarak değerlendirme
yapmak; cevapları, puanları ve güven aralıklarını kaydetmek.

## Planlanan özellikler

- Model ve kıyaslama seti kaydı
- Arka planda değerlendirme çalıştırma
- Cevapların puanlanması ve sonuçların saklanması
- Farklı değerlendirme koşularının karşılaştırılması
- Basit bir sonuç paneli

## Kullanılacak teknolojiler

Python 3.12, FastAPI, PostgreSQL, SQLAlchemy, Alembic, pytest,
ruff ve Docker.

## Yerel kurulum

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

Test hazırlığı tabloları `terazi_test` üzerinde oluşturur.
API testleri ayrı test oturumu kullanır ve her testin sonunda
veri değişiklikleri geri alınır. Kimlik sayaçları ilerleyebilir.

Testler, migration dosyalarının doğruluğunu ayrıca sınamaz.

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
python experiments/tokenizasyon.py
```

İlk çalıştırmada tokenizer dosyalarını indirmek için internet
bağlantısı gerekir.

Ölçüm dosyası:
`experiments/tokenizasyon_sonuclari.csv`

Yöntem, sonuçlar ve sınırlamalar:
[Tokenizasyon karşılaştırması](docs/tokenizasyon-karsilastirmasi.md)
