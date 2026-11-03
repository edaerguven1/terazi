# Türkçe Tokenizasyon Karşılaştırması

## Amaç

Aynı Türkçe metinlerin farklı tokenizer’larda kaç tokenla
temsil edildiğini karşılaştırmak.

## Yöntem

Günlük dil, ekli kelimeler, teknik ifadeler, sayı, tarih ve
Türkçe karakterler içeren 15 deneme metni kullanıldı.
Metinler bu çalışma için hazırlandı; temsili bir Türkçe
veri kümesi olarak değerlendirilmemelidir.

Üç tokenizer’a aynı metinler verildi.
add_special_tokens=False kullanıldı ve sohbet şablonu uygulanmadı.
Dil modelleri yüklenmedi veya cevap üretimi yapılmadı.

Tekrarlanabilirlik için depo sürümleri sabitlendi:

- ecloudtech/Erk-14B:
  8584b14a829d5cc803bc227f44e9012e36e8ad04
- Qwen/Qwen3-14B:
  40c069824f4251a91eefaf281ebe4c544efd3e18
- openai-community/gpt2:
  607a30d783dfa663caf39e06633721c8d4cfcd7e

Kullanılan Transformers sürümü: 5.21.0.

## Sonuçlar

| Tokenizer | Toplam token |
| --------- | -----------: |
| Erk-14B   |          272 |
| Qwen3-14B |          272 |
| GPT-2     |          406 |

Erk-14B ve Qwen3-14B, bu örneklemde GPT-2’den yaklaşık
%33 daha az token kullandı:

(406 - 272) / 406 × 100 ≈ %33

Erk-14B ile Qwen3-14B arasında her metinde token sayıları eşitti.
Bu ölçüm, bütün token kimliklerinin veya tokenizer dosyalarının
birebir aynı olduğunu tek başına kanıtlamaz.

Tarih ve saat içeren örnekte GPT-2, diğerlerinden daha az
token üretti: 28’e karşı 31. Toplamdaki avantaj her örnekte
avantaj olduğu anlamına gelmez.

## Yorum ve sınırlamalar

Erk-14B model kartı, temel modelin Qwen3 tokenizer’ını
kullandığını belirtiyor. Eşit token sayıları bu açıklamayla
uyumludur. Türkçeye özel ayrı tokenizer araştırması,
Erk-14B’nin tokenizer’ıyla karıştırılmamalıdır.

Bu ölçümde Erk-14B’nin Qwen3-14B’ye göre daha az token
kullandığı gözlenmedi. GPT-2’ye karşı fark ise Erk’e özgü
bir kazanım olarak sunulamaz; Qwen3 aynı sonucu verdi.

Örneklem küçük ve elle hazırlanmıştır. Sonuçlar Türkçenin
tamamına veya diğer tokenizer’lara genellenemez.
GPT-2 eski bir karşılaştırma noktasıdır.

Token sayısı; cevap doğruluğu, çalışma hızı veya doğrudan
maliyet ölçümü değildir.

Sonuçlar aynı metinler üzerindeki ham token sayılarına dayanır;
karakter veya kelime başına token oranları ayrıca hesaplanmamıştır.

## Yeniden çalıştırma

python -m experiments.tokenizasyonpython experiments/tokenizasyon.py

Ayrıntılı ölçümler:
experiments/tokenizasyon_sonuclari.csv

## Kaynak

https://huggingface.co/ecloudtech/Erk-14B
