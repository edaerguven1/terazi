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

## Çalıştırma

```powershell
python -m uvicorn main:app --reload
```

API dokümantasyonu: http://127.0.0.1:8000/docs

Bu aşamada veriler bellekte tutulur. Uygulama yeniden
başlatıldığında kayıtlar silinir.
