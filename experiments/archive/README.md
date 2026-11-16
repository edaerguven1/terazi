# Tarihsel geliştirme denemeleri

Bu betikler normal kurulum veya final ölçüm adımları değildir.
Önceki yöntem kararlarının nasıl oluştuğunu göstermek için korunurlar.

| Betik | Eski denemenin amacı |
| --- | --- |
| `belebele_deneme_seti.py` | Dört soruluk bağlantı setini hazırlamak |
| `belebele_rotasyon_seti.py` | Aynı dört sorunun seçeneklerini döndürmek |
| `puanlama_deneme.py` | Sahte cevaplarla puanlama ve bootstrap örneği |
| `erk_sablon_soru_deneme.py` | Düzeltilmiş şablonla tek soru sormak |
| `erk_few_shot_deneme.py` | Zero-shot ve few-shot çıktı biçimini karşılaştırmak |
| `erk_gramer_deneme.py` | Tek soruda harf gramerini denemek |
| `erk_gramer_gelistirme.py` | On sentetik soruda grameri sınamak |

İlk iki betik yerel veritabanına set ekler ve eski kurulumdaki sabit
kimlikleri kullanır. `erk_*` betikleri gerçek model çağrıları yapar.
Arşivde bulunmaları, güncel final protokolüyle çalıştıkları anlamına gelmez.

Gerekirse proje kökünden yeni modül yolu kullanılır:

```powershell
python -m experiments.archive.puanlama_deneme
```

Final protokolü serbest üretimdir; gramer denemeleri final sonuçlarına
karıştırılmaz. Ayrıntılar [ölçüm planında](../../docs/olcum-plani.md).
