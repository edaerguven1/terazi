# Terazi — canlı sunum ve anlatım provası

Amaç: sistemi kendi başına açmak, bir ölçümün izini göstermek ve temel
kararları kod üzerinden açıklamak. Bu bir yapılmış sunum kaydı değildir;
prova sırasında aşağıdaki adımların uygulanması gerekir.

## Ön hazırlık: paneli aç

Proje kökünde Docker Desktop Linux motoru açıkken:

```powershell
docker compose up -d --build
docker compose ps
```

Bu komut PostgreSQL, migration ve API'yi açar; worker profili seçmez.
Önceden açık worker'lar varsa yeni profil seçmeden de çalışabilirler;
yalnızca kayıtlı sonuçları göstereceksen worker'ları durdur:

```powershell
docker compose stop worker worker-evren worker-local
```

Panel: `http://127.0.0.1:8001/`. Sağlık: `/health`; final rapor: `/final-report`.
Kullanılacak veritabanını karıştırma: Docker `terazi_docker`, yerel Python
varsayılan `.env` ile genellikle `terazi` kullanır. Yerel `8000` ile Docker
`8001` aynı geçmişi göstermek zorunda değildir.

Panel boşsa önce veri kaynağını kontrol et. Yeni kurulum kendiliğinden
eski ölçümleri üretmez; mevcut ölçümler için yedek geri yüklenir.
[Devir rehberi](devir-rehberi.md) kurulum ve geri yükleme adımlarını açıklar.

## Yirmi dakikalık anlatım sırası

| Süre | Gösterilecek şey | Açıklanacak konu |
| --- | --- | --- |
| 0–2 dk | Projenin amacı | Aynı sorularla model yanıtlarını, puanı ve yöntemi izleyebilmek |
| 2–5 dk | [Mimari akış](devir-rehberi.md#mimari-ve-kayıtların-görevi) | Panel/API, PostgreSQL ve worker ayrı sorumluluklara sahip |
| 5–9 dk | Panelde final sonuçları ve bir koşu ayrıntısı | Doğruluk, seçim çıkarılabilirliği, katı biçim ve güven aralığı |
| 9–13 dk | Küçük geliştirme koşusu | Oluşturma, kuyruğa alma, uygun worker ve ilerleme |
| 13–16 dk | Aşağıdaki üç kod noktası | Sahiplenme, HTTP dışında DB oturumu ve puanlama |
| 16–18 dk | [Final sonuç raporu](final-sonuc-raporu.md) | Örneklem, eşli farklar, farklı donanım/sağlayıcı koşulları |
| 18–20 dk | Sorular ve kararlar | Hatalardan öğrenilenler ve kapsam sınırları |

Başlangıç için kendi cümlenle söyle:

> Terazi, seçtiğim modelin sabit bir soru kümesindeki cevaplarını kaydedip
> puanlayan ve başka koşularla karşılaştıran bir değerlendirme uygulaması.
> Yalnızca puanı değil, kullanılan soru kapsamını ve yöntem ayarlarını da saklıyor.

## Bir sonucu kaynağına kadar göster

Belebele'de Gemma %93 gözlenmiştir; 100 sorunun 93'ünde doğru seçim
çıkarılmıştır. Bu sayı tek başına genel Türkçe başarımı değildir.

1. Panelde ilgili final koşusunu aç; bu kurulumda Koşu 18.
2. `results/run_18_summary.json` içindeki `results.correct=93`, `total=100`
   ve `settings` alanlarını göster.
3. `results/run_18.csv` içinde bir `response`, `expected`, `accuracy` ve
   `format_valid` satırını göster. Doğru seçimin çıkarılması ile yalnızca
   tek harf yazmanın ayrı ölçüldüğünü anlat.
4. `scoring_service.py` içindeki `score_saved_answer` ve `scoring.py`
   içindeki `evaluate_leading_choice` / `parse_leading_choice` fonksiyonlarına git.
5. Güven aralığı için `bootstrap_grouped_accuracy_interval`, iki modelin
   farkı için `bootstrap_grouped_accuracy_difference_interval` fonksiyonunu göster.

Beklenen anlatım: Aynı soruların iki modeldeki puanları eşlenir, gruplar
yerine koyarak yeniden seçilir ve fark dağılımından aralık hesaplanır.
İki ayrı güven aralığının örtüşmesine bakarak anlamlılık kararı verilmez.

## Küçük koşuyu canlı göster

Final 100 soruluk seti yeniden çalıştırma. Panelden önceden hazırlanmış
küçük bir geliştirme setini ve erişimi doğrulanmış modeli seç. Bu DB'de
Belebele dört soruluk bağlantı seti buna uygundur; numarasını ezberleme,
adına ve soru sayısına bak. Yeni kurulumda bu set yoksa onu ayrıca
hazırlamadan bu adım hazır kabul edilmez.

Koşuyu oluşturunca `pending`; kuyruğa alınca `queued` olur. Ardından
erişimi olan **tek** sağlayıcı için şu alternatiflerden biri çalıştırılır:

```powershell
docker compose --profile evren up -d --build
docker compose --profile aigency up -d --build
docker compose --profile local up -d --build
```

Bu aşama gerçek model çağrısı yapar ve kullanım hakkı tüketebilir.
Yerel profil için llama-server ayrıca açık olmalıdır. Çağrı yavaşsa
panikleyip aynı soruyu yeniden gönderme; ilerleme/logları göster:

```powershell
docker compose logs --tail 30 worker-evren
```

Diğer sağlayıcılarda servis adı `worker` veya `worker-local` olur.
Sunumda uzak erişim yoksa bu adımı canlı tamamlanmış gibi anlatma;
kayıtlı koşu ve ham kanıt dosyaları üzerinden akışı açıkla.

## Koddan göstereceğin üç nokta

| Kod noktası | Açıklayacağın şey |
| --- | --- |
| `evaluation_runner.py`: `select_queued_run` | Sağlayıcı/kimlik filtresi ve `with_for_update(..., skip_locked=True)` ile uygun işi seçer; başka bağlantının kilitlediği koşuyu beklemeden atlar |
| `evaluation_service.py`: `prepare_question_execution`, `ask_and_save_answer` | Sahiplenme HTTP öncesi commit edilir; HTTP boyunca DB oturumu tutulmaz; hata belirsizse otomatik yeniden gönderim engellenir |
| `evaluation_service.py`: `save_execution_answer`; `scoring_service.py`: `score_saved_answer` | Ham cevap önce saklanır; kayıtlı doğru seçenekle karşılaştırma ve puan kaydı ayrı iştir |

`main.py` içindeki `/runs` ve `enqueue` rotaları kullanıcı isteğini alır;
model çağrısının tamamlanmasını o HTTP isteğinde bekletmez.
`Run.settings` yöntem kaydıdır; `Answer.response_text` gerçek cevap,
`Score.metric_name/value` metrik ve puandır. Dosyanın adını değil,
değişkenin hangi bilgiyi taşıdığını göstererek anlat.

## Kısa soru–cevap hazırlığı

- **Completed olması doğru cevap verdiğini mi gösterir?** Hayır; iş akışı
  bitti. Doğruluk Score kayıtlarından ayrı hesaplanır.
- **Model çağrısını neden rollback ile geri alamıyorsun?** DB transaction'ı
  dış sağlayıcının işlemini veya tüketimini geri alamaz.
- **Neden uncertain var?** İstek karşıda işlenmiş olabilir; bunu bilmeden
  otomatik tekrar göndermek ikinci çağrı ve ücret riski doğurur.
- **574/576 test neyi kanıtlar?** Sayı sürüme göre değişir; testler kodun
  beklenen davranışlarını sınar. Sahte istemci testi gerçek model başarımı değildir.
- **Erk'in biçim uyumu %0 iken doğruluğu nasıl %88?** Birçok cevap tek harf
  yerine `B) ...` verdi; ortak kural açık seçimi çıkarabildi. Biçim ve seçim
  doğruluğu farklı davranışları ölçer.
- **Bu puanlar liderlik tablosuyla aynı mı?** Hayır; bütçeli altkümeler,
  TurkMorfBench uyarlaması, nicemleme ve sağlayıcı sınırları açıklanmıştır.
- **Yeni set/model için motoru yeniden yazar mısın?** Desteklenen yapıya
  uyan veri/modelde hayır; yeni sağlayıcı veya görev türünde uyarlama gerekir.

## Kendi başına prova kontrolü

- [ ] API/paneli doğru veritabanıyla açtım.
- [ ] Bir sonucu CSV → özet → puanlama fonksiyonuna kadar izledim.
- [ ] Pending, queued, running, completed ve failed farkını anlatabildim.
- [ ] Sahiplenme, HTTP ve kayıt transaction'larının sırasını anlattım.
- [ ] Küçük canlı koşuyu veya erişim yoksa kayıtlı kanıt yolunu gösterdim.
- [ ] Bir sınırı ve onu neden kapsam dışında tuttuğumu açıkladım.

Bu kutular kullanıcı tarafından uygulandığında işaretlenir. Belgenin
hazırlanması sunumun veya kullanıcının öğrenme provasının tamamlandığı anlamına gelmez.
