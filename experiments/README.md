# Betik rehberi

Normal kullanımda koşu panelden oluşturulur ve kuyruğa alınır.
`worker.py` proje kökünden uygun sağlayıcıyla çalıştırılır.
Buradaki betiklerin hepsini sırayla çalıştırmak gerekmez.

## Kullanılan araçlar

| Amaç | Betik |
| --- | --- |
| Mevcut koşuyu çalıştırma / raporlama | `kosu_calistir.py` |
| Kayıtlı cevapları CSV'ye aktarma | `sonuc_disa_aktar.py` |
| Belirsiz veya yarıda kalan işlemi inceleme | `kosu_bakim.py` |
| Kayıtlı cevaplarda ayrı seçim analizi | `secim_dogrulugu_incele.py` |
| Bağlam uzunluğunu önceden kontrol etme | `baglam_kontrol.py` |
| Sabit bütçeli örneklemi hazırlama / yükleme | `butceli_olcum_hazirla.py`, `butceli_olcum_yukle.py` |
| Setleri ve altı final koşusunu birlikte yükleme (demo) | `demo_yukle.py` |
| Kaynak setleri yükleme | `belebele_yukle.py`, `turkmorfbench_cekirdek_yukle.py` |
| TurkMorfBench istem manifesti hazırlama | `turkmorfbench_hazirla.py` |
| Yerel modelin düzeltilmiş şablonunu hazırlama | `erk_sablon_hazirla.py` |

Komutlar proje kökünden `python -m experiments.BETIK_ADI` biçiminde
çalıştırılır; `.py` uzantısı yazılmaz. Parametreler ve çalışma sırası için
[kullanım belgesi](../docs/kullanim.md), [ölçüm planı](../docs/olcum-plani.md) ve
[kurtarma rehberi](../docs/arka-plan-kosulari.md) kullanılır.
`kosu_calistir.py` tamamlanmamış koşuda gerçek model çağrısı yapabilir;
`kosu_bakim.py` seçilen eyleme göre kayıt değiştirebilir.

## Bağlantı ve öğrenme örnekleri

`aigency_*`, `evren_baglanti.py`, `evren_tek_soru.py`,
`yerel_erk_deneme.py`, `istem_tasarimi.py`, `yapili_cevap.py`,
`belebele_incele.py`, `turkmorfbench_incele.py` ve
`turkmorfbench_tek_soru.py` bağlantı veya öğrenme örnekleridir.
Model çağıran örnekler kredi tüketebilir; final koşularını hazırlamak
için tekrar çalıştırılmaları gerekmez.

`tokenizasyon.py`, `tokenizasyon_sonuclari.csv` ve `maliyet_hesabi.py`
tokenizasyon çalışmasına aittir. `belebele_on_olcum_seti.py` eski
40 soruluk ön ölçümü, `turkmorfbench_deneme_yukle.py` dört maddelik
bağlantı setini hazırlar. Bunlar final altkümelerini oluşturmaz.

`kontrol_test_semasi.py` ve `test_semasi_baslangic.py` eski test şemasının
geçişi için korunur. Normal kurulumda veya her test öncesinde çalıştırılmaz;
ayrıntılar [kullanım belgesindedir](../docs/kullanim.md#testler).

## Tarihsel teşhisler

Tamamlanan seçenek rotasyonu, ilk puanlama ve yerel çıktı biçimi
denemeleri [archive/](archive/README.md) altında tutulur.
Kaynak JSON manifestleri ve CSV ölçümleri yeniden üretilebilirlik için korunur.
