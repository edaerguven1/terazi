# Terazi Veritabanı Şeması

```mermaid
erDiagram
    models ||--o{ runs : kullanilir
    benchmarks ||--o{ questions : icerir
    benchmarks ||--o{ runs : kullanilir
    runs ||--o{ answers : icerir
    questions ||--o{ answers : yanitlanir
    answers ||--o{ scores : puanlanir

    models {
        int id PK
        varchar name
        text description
        varchar provider
        int assistant_id
    }

    benchmarks {
        int id PK
        varchar name
        text description
    }

    questions {
        int id PK
        int benchmark_id FK
        text question_text
        text expected_answer
    }

    runs {
        int id PK
        int model_id FK
        int benchmark_id FK
        varchar status
    }

    answers {
        int id PK
        int run_id FK
        int question_id FK
        text response_text
    }

    scores {
        int id PK
        int answer_id FK
        varchar metric_name
        float value
    }
```

## Kurallar

- PK: Kaydın benzersiz kimliğini belirleyen birincil anahtar.
- FK: Başka bir tablodaki kayda bağlanan yabancı anahtar.
- Her soru bir kıyaslama setine bağlıdır.
- Her koşu bir model ve bir kıyaslama setine bağlıdır.
- Her cevap bir koşuya ve bir soruya bağlıdır.
- Aynı koşu ve soru için en fazla bir cevap kaydedilebilir.
- Her puan bir cevaba bağlıdır.
- Aynı cevap ve ölçüt için en fazla bir puan kaydedilebilir.

## Bilinen eksikler

- Bir cevabın sorusunun, koşuda kullanılan kıyaslama setine ait
  olduğunu doğrulayan ek kontrol henüz uygulanmadı.
- Soru seçenekleri, koşu ayarları ve değerlendirme yönteminin
  sürüm bilgileri sonraki geliştirmelerde tamamlanacak.
