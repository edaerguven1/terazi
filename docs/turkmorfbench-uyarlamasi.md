# TurkMorfBench harf seçmeli uyarlaması

## Kaynak

- Paket: turkmorfbench 3.8.0
- Katman: çekirdek, 1.836 madde
- Kaynak: https://pypi.org/project/turkmorfbench/
- Seçenek dağılımı: 1.323 üçlü, 496 dörtlü, 17 beşli madde.

Kaynak maddeler ve seçenek sıraları değiştirilmedi.
Bütün çekirdek maddeler, dönüştürücünün yapı ve altın cevap
tutarlılığı kontrollerinden geçti. Bu kontrol dilbilimsel
doğruluğun bağımsız doğrulaması değildir.

## Yöntem

Terazi uyarlamasında seçenekler harflerle sunulur.
Modelin verdiği harf, kayıtlı doğru seçeneğin harfiyle karşılaştırılır.
İstemde doğru cevap veya doğru seçenek konumu belirtilmez.

Bu yöntem, paketin log-olasılık temelli birincil protokolünden
farklıdır. Sonuçlar resmî liderlik tablosuyla doğrudan karşılaştırılmaz.

## İlk bağlantı denemesi — 3 Kasım 2026

- Kaynak: turkmorfbench:3.8.0:cekirdek:06e56260f0cb
- Görev: özel ada yönelme hâli eki getirme.
- AIGENCY asistanı: Alparslan, ID 16.
- Altta çalışan model sürümü bu denemede doğrulanmadı.
- Beklenen harf: B.
- Alınan yanıt: B.
- Puan: 1; biçim geçerli.

Tek madde genel başarı ölçümü değildir; güven aralığı hesaplanmadı.

## Mevcut kapsam

Özel ad kategorisindeki yönelme görevleri için açıklama otomatik
hazırlanır. Çekirdek veride bu grupta 92 madde bulunur.

Diğer kategori ve görevler henüz desteklenmez; yanlış açıklamayla
devam edilmemesi için reddedilir.

Gerçek model bağlantısı yalnızca bir maddede denenmiştir.
Toplu çalıştırma ve veritabanı bağlantısı henüz tamamlanmadı.