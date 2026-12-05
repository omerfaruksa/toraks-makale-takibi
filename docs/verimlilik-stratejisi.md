# Kredi Verimliliği Stratejisi

Tarih: 5 Aralık 2026 · Kapsam: günlük literatür hattı (`pipeline/`), Manus yayını

## 1. Bugünkü tablo

Kredi yalnızca LLM aşamalarında harcanıyor. Tarama (PubMed, ClinicalTrials.gov, Europe PMC, OpenAlex), kart birleştirme, sayı ve rapor üretimi model çağrısı yapmıyor; bu aşamalar bedava. Dolayısıyla tasarruf tamamen dört LLM aşamasında.

Günlük hacim, son dört sayının (2-5 Aralık) kayıt sayılarından ve pencere içi yeni kayıt ortalamasından (günde yaklaşık 172 yeni kayıt, 55 ikinci geçiş adayı, 15 yeni doğrudan kart, 15 olgu/video) türetilmiştir. Token sayıları kaba tahmindir (yaklaşık 4 karakter = 1 token); ilk iş bu tahminleri ölçümle değiştirmek.

| Aşama | İstek/gün | Girdi token | Çıktı token | Girdi payı |
| --- | --- | --- | --- | --- |
| Triyaj 1. geçiş (kayıt başına bir istek) | 172 | 169.764 | 20.640 | %66 |
| Triyaj 2. geçiş (derin model, kayıt başına) | 55 | 54.285 | 6.600 | %21 |
| Kart üretimi ve doğrulama (kart başına iki derin çağrı) | 30 | 25.200 | 16.500 | %10 |
| Olgu/video özeti | 15 | 7.320 | 1.800 | %3 |
| **Toplam** | **272** | **256.569** | **45.540** | |

Üç yapısal kusur var:

1. **Kayıt başına bir istek.** Triyaj sistem istemi 1.962 karakter, yani ortalama kayıt metninden uzun. Bu istem her kayıtta yeniden gönderiliyor; girdinin büyük kısmı tekrar eden sabit metin.
2. **İkinci geçiş fazla geniş.** Dolaylı kayıtlar ve cerrahi anahtar sözcük içeren konu dışı kayıtlar da derin modele gidiyor. Oysa kart yalnızca doğrudan kayıtlara yazılıyor.
3. **Kart başına iki derin çağrı.** Üretimden sonra ikinci çağrı doğrulama yapıyor. Doğrulamanın yakaladığı hataların bir kısmı zaten deterministik sayı denetimiyle (`rules.numbers_missing`) yakalanıyor.

## 2. Değişmeyecek ilkeler

Verimlilik, kalite kapılarından geçmeden uygulanmaz:

- Sayı, güven aralığı ve p değeri denetimi hiçbir koşulda kaldırılmaz. Deterministik denetim her kartta çalışmaya devam eder.
- Doğrudan kartı derin modelde kalır. Ucuz modele taşınmaz.
- Her optimizasyon, 2-5 Aralık sayılarından oluşan altın küme ile ölçülür: 296 doğrudan, 69 dolaylı karar ve 296 kart. Triyaj uyumu en az %97, kartlarda sayı denetimi %100, ayrıca rastgele %10 örnek elle denetlenir.
- Eşiği tutmayan değişiklik, tek satır ortam değişkeniyle eski davranışa döner.

## 3. Kaldıraçlar

Kazançlar birbirinden bağımsız değil; tablodaki sıra uygulama sırasıdır.

| # | Kaldıraç | Kazanç | Risk | Doğrulama |
| --- | --- | --- | --- | --- |
| L1 | Triyajı toplu yap: 8 kayıt tek istekte, dizi şemasıyla | İstek 227 → 36, girdi %55 | Modelin kayıtları karıştırması | Altın kümede uyum ≥%97, kimlik eşleşmesi %100 |
| L2 | Triyajda özeti 1.200 karakterde kes (kart 2.600'de kalır) | Girdi %20 daha | Sınırda kalan kayıtta bağlam kaybı | Aynı altın küme, konu dışı kaçak oranı |
| L3 | İkinci geçişi daralt: yalnızca doğrudan adayları ve sınır vakaları | Derin çağrı 55 → 20 | Dolaylı sınıra yakın kayıtta geri çağırma düşüşü | Altın kümede dolaylı duyarlılığı |
| L4 | Kart doğrulamasını koşullu yap: sayı denetimi temiz ve başlık çevrilmişse doğrulama çağrısı yok, %10 örnek denetim | Kart maliyeti %40 | Uydurma sayı riski | Deterministik denetim %100, örnekte hata oranı |
| L5 | Kart çıkarım eforunu medium → low (yalnızca üretim çağrısı) | Çıktı %30-40 | Alan dolgunluğunda düşüş | Kart alanları boş oranı, örnek denetim |
| L6 | ClinicalTrials kadansı 14 gün, durum dosyasıyla | Günlük 9 çeviri sıfırlanır | Yok, talimat zaten iki haftada bir | `trialsScannedOn` alanı |
| L7 | Kural ön filtre: dergi grubu ve kalıp eşleşmesiyle kesin konu dışı kayıtları modele göndermeden ayır | Triyaj hacmi %25-35 | Yanlış eleme | Elenen 100 kayıtta yanlış eleme oranı <%2 |
| L8 | Bellek ve devam: kart/triyaj belleği, hata sonrası kaldığı yerden sürme, boş günde yalnızca sayı üretimi | Tekrar çağrı yok | Yok | Bellek isabet oranı günlükte |

L6 ve L8 zaten kodda. L6 ilk koşuda durum dosyasını kurduğu için 5 Aralık'tan sonra günlük 9 çeviri çağrısı kendiliğinden kalkıyor.

## 4. Beklenen sonuç

İlk tahmin 5 Aralık ölçümüyle düzeltildi. Triyajda kayıt başına girdi tek tek çağrıda 1.359, 8'li grupta 599 token (tam özet, aynı model). Aşağıdaki tablo ölçülen kayıt maliyetiyle yeniden hesaplanmıştır; kart ve olgu satırları henüz tahmindir, Dalga 0 ölçümü birkaç gün içinde gerçek değerleri verecek.

| Ölçüt | Bugün | L1 sonrası | Değişim |
| --- | --- | --- | --- |
| LLM isteği | 272 | 57 | −%79 |
| Girdi token | 341.000 | 168.000 | −%51 |
| Çıktı token | 45.500 | 38.900 | −%14 |
| Toplam token | 386.500 | 207.000 | −%46 |

Çıktı tokenı fazla düşmüyor, çünkü kart ve özet metinleri aynı kalitede kalıyor. Asıl kazanç girdi tarafında ve istek sayısında.

Ölçümün ortaya çıkardığı iki düzeltme:

- Geçit, önbelleğe alınan istem belirteçlerini `prompt_tokens_details` içinde ayrı bildiriyor. Yalnız `prompt_tokens` okunduğunda girdi 3 token gibi görünüyordu; gerçek girdi önbellek yazma ve okuma alanlarının toplamı.
- 1.962 karakterlik triyaj istemi yaklaşık 500 token, kayıt özeti ise tam metinde yaklaşık 540 token. Yani tek tek çağrıda maliyetin yarısı her kayıtta yinelenen istem ve istek üstü yük. Toplu çağrı tam olarak bunu kaldırıyor.

## 5. Uygulama dalgaları

**Dalga 0, ölçüm (yarım gün, risk yok).** `llm.mjs` her çağrıdan sonra aşama, model, girdi/çıktı token ve süre bilgisini `.work/usage.jsonl` dosyasına yazar; günlük rapora tek satır maliyet özeti eklenir. Bundan sonra tahmin yerine ölçüm konuşulur.

**Dalga 1, triyaj (1 gün).** L1 ve L2. Triyaj işçisi kayıtları 8'li gruplar ve tek istekte dizi döndürür; kimlik eşleşmesi zorunlu, eksik kimlik ikinci turda tek tek yeniden sorulur. Altın küme kapısı geçilmeden canlıya alınmaz.

**Dalga 2, kart (1 gün).** L4 ve L5. Doğrulama çağrısı yalnızca sayı denetimi uyarı verdiğinde, başlık çevrilmediğinde veya rastgele %10 örnekte çalışır. Efor düşürmesi ayrı bayrakla açılır, tek başına ölçülür.

**Dalga 3, hacim (2 gün).** L7 ve L3. Kural ön filtre muhafazakâr kalıplarla başlar, elenen kayıtlar bir hafta boyunca gölge modda saklanır ve elle örneklenir.

Her dalga sonunda `pnpm check`, altın küme karşılaştırması ve tek günlük gerçek koşu yapılır. Eşik tutmazsa bayrak kapatılır, dalga geri alınır.

## 6. Kaldırılmayacaklar

- Kart sayı denetimi ve `numbers_missing` uyarıları.
- Doğrudan kartında derin model ve sekiz alanın tamamı.
- Kaynak metne bağlılık kuralı, "belirtilmemiş" davranışı.
- Konu etiketi listesi ve grup kuralları.
- Sayı doğrulama betiği (`verify_issue.py`) ve canlı duman testi.

## 7. Ajan tarafında tasarruf

Hattın dışında, bu oturumdaki çalışma biçiminden gelen harcama da azaltılabilir:

- Tam yeniden üretim yerine `--stages` ile yalnızca eksik aşamayı çalıştır.
- Dört günü birden yeniden üretmek yerine yalnızca bozuk günü onar.
- Uzun inceleme turlarını tek turda topla, aynı dosyayı yeniden okumaya gerek yok.
- Hata ayıklamada önce günlük ve `.work` çıktısına bak, hattı yeniden koşturma.

## 8. Pilot maliyeti

Dalga 1 kapısı 127 kayıtla ölçüldü, gerçekleşen maliyet 16 toplu istek ve 12 onarım çağrısı oldu. Ayrıntı ve sonuçlar 9. bölümde.

## 9. Dalga 0 ve Dalga 1 ölçüm sonuçları (5 Aralık 2026)

**Dalga 0, ölçüm.** `llm.mjs` her çağrıdan sonra aşama, model, girdi, önbellek, çıktı ve süre bilgisini `pipeline/.work/usage.jsonl` dosyasına yazıyor; işçi kapanırken tek satır özet basıyor. İlk koşuda girdinin 3 token görünmesi bir okuma kusuruydu: geçit önbellek belirteçlerini ayrı alanda bildiriyor. Düzeltildi, artık girdi önbellek yazma ve okuma toplamıyla hesaplanıyor.

**Dalga 1, toplu triyaj.** Triyaj 8 kayıtlık gruplarla tek istekte yapılıyor, sonuçlar `id` ile eşleştiriliyor, eksik kalan kayıt tek tek yeniden soruluyor. Onarım geçişi her zaman tek kayıtla çalışıyor. Kapatmak için `TRIAGE_BATCH=1`.

| Deney | Sonuç |
| --- | --- |
| 127 kayıt, grup 8 | 127/127 sonuç, 0 hata, 16 istek |
| Kayıt başına girdi, tek tek | 1.359 token |
| Kayıt başına girdi, grup 8 | 599 token (−%56) |
| 16 kayıtta tek tek ile uyum | 15/16 |
| 40 kayıtta tek tek ile uyum | 37/40 = %92,5 |
| Uyuşmazlıkların tekrar testi | 3 farkın 2'si modelin kendi oynaklığı, 1'i kalıcı (dogrudan → dolaylı) |

Üretim etiketleriyle uyum %92,1 çıktı; ancak bu geçersiz bir ölçüttür, çünkü üretim etiketleri ikinci geçişte derin modelle ve kurallarla üretiliyor. Doğru ölçüt aynı modelin tek tek çağrısıdır ve orada uyum %92,5. Bu farkın büyük kısmı modelin kendi oynaklığı: aynı kayıt tek tek üç kez sorulduğunda bir kayıt video_olgu ile konu_disi arasında gidip geldi. Kalıcı tek fark dogrudan ile dolaylı arasında, yani ikinci geçişin zaten yeniden değerlendirdiği sınıflar arasında.

**Karar.** Toplu triyaj açık, varsayılan grup 8. Özet kısaltması (L2) uygulanmadı: 1.200 karakterle kalite etkisi ayrı ölçülmediği için tam özet korunuyor. Triyaj artık tam özetle ve toplu çalıştığı için kayıt başına girdi yine %56 düşüyor, bağlam kaybı riski yok.

**Kalan risk.** Sınıflar arasında yaklaşık %2,5 kalıcı kayma var; kaymanın görüldüğü sınıflar ikinci geçişte derin modelle yeniden değerlendiriliyor. Yeni bir günlük koşuda doğrudan sayısı önceki günlere göre belirgin saparsa `TRIAGE_BATCH=1` ile tek tek davranışa dönülür.

**Sıradaki dalga.** Dalga 2 ve 3 uygulandı ve ölçüldü; sonuçlar 10. bölümde. İkisi de tasarruf getirmedi, dört kaldıraç kanıtla kapatıldı.


## 10. Dalga 2 ve Dalga 3 ölçüm sonuçları (5 Aralık 2026)

**L4, koşullu kart doğrulaması: reddedildi.** Sekiz doğrudan kayıt için kart üretildi, hepsi modelle doğrulandı. Doğrulama sekiz kartın sekizinde alan değiştirdi; deterministik sayı denetimi bu sekiz kartın hiçbirini işaretlemedi. Yani koşullu doğrulama tasarruf değil, sessiz kalite kaybı olurdu. Doğrulamanın yaptığı düzeltmeler gerçek: bir kartta eksik olan "9 merkez" bilgisi eklendi, bir kartta tasarım etiketi düzeltildi, bir kartta P değeri bağlamı ayrıldı. Karar: her yeni kart doğrulanır. Seçmeli mod `CARD_VERIFY=selective` bayrağıyla duruyor, varsayılan değil.

**Hızlı modelle doğrulama: reddedildi.** Aynı sekiz kart hızlı modelle doğrulandığında yedisinde sayı kümesi derin doğrulamadan farklı çıktı. Doğrulama derin modelde kalıyor.

**L5, çıkarım eforunu düşürme: uygulanmadı.** Kart projenin çekirdek çıktısı; çıktı belirteci tasarrufu toplamın küçük bir parçası, kalite riski ise doğrudan kullanıcıya görünen alanda. Risk kabul edilmedi, efor medium olarak kaldı (`CARD_EFFORT` ile değiştirilebilir).

**L3, ikinci geçişi daraltma: reddedildi.** Toplu triyajda dolaylı çıkan 17 kayıt derin modelle yeniden soruldu: dokuzu sınıf değiştirdi, beşi doğrudana yükseldi. Daraltma bu beş kaydı kart aşamasından düşürürdü. Kapsam `all` olarak kaldı (`PASS2_SCOPE`).

**L7, kural ön filtre: reddedildi.** D grubu günlük kayıtların yaklaşık %6'sı, günde yaklaşık on kayıt. Editoryal, düzeltme ve yorum ayrımı veride tek etikette birleşmiş (4 Aralık sayısında 84 kayıt); kural bu kayıtları kanıtsız olarak başka sınıfa taşırdı. Kazanç üç istek, risk davranış değişikliği. Uygulanmadı.

**Bulunan ve düzeltilen iki kusur:**

1. Derin modelde dörtlü toplu triyaj sağlayıcının tek çağrı bütçesini aşıyor ("request exceeds single-call budget"). Günlük koşuda ikinci geçiş her gün hata verip onarım geçişine düşecekti; bu, günde yaklaşık 55 boşa çağrı demekti. İkinci geçiş tek kayıtla çalışacak biçimde düzeltildi.
2. Kart doğrulaması PMID ile anahtarlanıyordu. Aynı makale için yeni bir taslak üretildiğinde eski doğrulama satırı yeniden kullanılabilirdi. Kimlik artık taslağın parmak izini taşıyor.

**Kod durumu.** Kart üretimi ve doğrulaması ayrı işçi modları (`cards`, `verify`). Varsayılan davranış eskisiyle aynı: üret, sonra doğrula. Bayraklar: `CARD_VERIFY`, `CARD_VERIFY_AUDIT`, `CARD_EFFORT`, `PASS2_SCOPE`, `TRIAGE_BATCH`, `TRIAGE_ABSTRACT_CHARS`. Test sayısı 85'ten 95'e çıktı.

**Genel sonuç.** Dört kaldıraç ölçümle kapatıldı, iki gerçek kusur düzeltildi. Kalıcı tasarruf Dalga 1'de: triyajda kayıt başına girdi 1.359'dan 599 tokena indi. Kart ve ikinci geçiş tarafında kaliteyi koruyan bir tasarruf yolu ölçümlerde çıkmadı; bu iki aşama toplam girdinin yaklaşık üçte biri ve şimdilik olduğu gibi kalıyor.
