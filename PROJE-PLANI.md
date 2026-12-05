# Göğüs Cerrahisi Literatür Takibi — bütünleşik proje planı

Bu belge projenin güncel ve tek başvuru kaynağıdır. Önceki tarihli taslaklar,
denetim notları ve kaynak araştırmaları farklı bir görev, zamanlama veya yayın hedefi
tarif etmiş olabilir; bu depoda güncel karar olarak yalnızca bu plan geçerlidir.

## 1. Amaç ve kapsam

Göğüs cerrahisi literatürünü her gün tarayan, belirlenmiş dergileri kaynak ve ISSN
listesinden izleyen, kayıtları klinik ilgilerine göre ayıran ve doğrudan ilgili
çalışmalar için yapılandırılmış Türkçe okuma kartları üreten bir web sitesi kurmak.
ClinicalTrials.gov kayıtları iki haftada bir ayrıca güncellenir.

Proje bir literatür keşif ve okuma aracıdır; klinik karar desteği veya hasta takibi
değildir. Hasta verisi toplanmaz. Site, makalenin tam metnini yeniden yayımlamaz.

### İçerik çıktıları

1. Her gün üretilen sayı: makaleler, sınıflandırma, dergi/kaynak kapsamı ve güncelleme
   zamanı.
2. Doğrudan ilgili çalışmalar için kart: Türkçe başlık, özgün başlık, künye, kaynak
   bağlantısı, erişim bilgisi, çalışma özeti ve kaynakta bulunan yöntem/sonuç alanları.
3. Dolaylı kayıtlar için başlık, künye ve kaynağa dayalı tek cümlelik sonuç.
4. ClinicalTrials.gov için NCT kimliği, durum, faz, hedef örneklem, birincil sonlanım,
   sponsor ve kayıt/sonuç güncelleme tarihi.
5. Her yayında taranan ve erişilemeyen kaynakların açık kaydı.

## 2. İçerik ve doğruluk kuralları

- Yalnızca erişilen PubMed özeti, açık tam metin veya kaynak API'sinden alınan kayıt
  kullanılabilir. Tam metne erişilmemişse bu durum saklanmaz; kart iddiası üretilmez.
- Sayısal sonuçlar kaynakta yazdığı biçimde aktarılır. Yuvarlama, yeniden hesaplama ve
  kaynaktan çıkarılamayan tahmin yapılmaz.
- Bulunmayan yöntem/sonuç alanı boş bırakılır veya arayüzde gösterilmez; tahmin edilmez.
- Özet ile açık tam metin çelişirse fark belirtilir ve hangi kaynağın kullanıldığı yazılır.
- Klinik öneri verilmez; hasta bilgisi istenmez veya işlenmez.
- Makale başlığı ve dergi adı özgün dilinde korunur; Türkçe açıklama ayrı alanda tutulur.
- Özet ve künye dışında telifli tam metin yayımlanmaz.
- Model çıktısı kaynak metnin yerine geçmez; sayısal iddialar ve temel çalışma alanları
  otomatik ve örneklemeli insan denetiminden geçer.

## 3. Tarama ve sınıflandırma

### 3.1 Kaynaklar

Öncelik sırası:

1. **PubMed:** dergi listesindeki basılı, elektronik ve eski ISSN'ler OR ile eşlenir;
   günlük tarama yayın tarihine değil PubMed giriş tarihine (`[edat]`) dayanır.
2. **Konu sorgusu:** dergi listesinin dışında yayımlanmış torasik cerrahi kayıtlarını
   MeSH ve başlık/özet terimleriyle yakalar; dergi taramasındaki kayıtlar tekilleştirilir.
3. **ClinicalTrials.gov:** kayıt ilk yayın tarihi, sonuçların ilk yayın tarihi ve son
   güncelleme tarihi kullanılır. İki haftalık güncellemede önceki NCT kayıtlarıyla
   karşılaştırma yapılır; uzun kesintilerde son başarılı taramadan itibaren aranır.
4. **Dergi akışları ve Crossref:** PubMed dışında kalan veya gecikmeli indekslenen
   dergileri tamamlar; kaynak, tarih ve özetin gerçekten mevcut olup olmadığı kaydedilir.
5. **TR Dizin ve DergiPark:** yalnızca erişim ve kullanım koşulları tekrar doğrulandıktan
   sonra otomasyona eklenir. Eski erişim denemeleri güncel erişim garantisi değildir.

ScienceDirect RSS kayıtlarında standart tarih bulunmadığından ve yayıncı metin/veri
madenciliğiyle ilgili haklarını saklı tuttuğundan dört dergi için bunun yerine yalnız
Crossref üst verisi alınır. Bu kaynaklar aynı kapsamı veya güncelliği garanti etmez.

Dergi/ISSN envanteri tek bir makinece okunabilir CSV'de tutulur. Her satırda ISSN'ler,
dergi grubu, tarama yöntemi, kaynak bağlantısı ve doğrulama tarihi bulunur. Kaynak
erişilemezse bu durum başarılı tarama gibi gösterilmez.

### 3.2 İlgi sınıfları

- **Doğrudan:** torasik cerrahi tekniği, cerrahi karar, perioperatif yönetim veya cerrahi
  sonuç üzerine çalışma.
- **Dolaylı:** cerrahi kararı etkileyebilecek torasik onkoloji, pulmoner tıp, görüntüleme
  veya biyobelirteç çalışması; cerrahi işlem/sonuç ana değişken değildir.
- **Konu dışı:** göğüs cerrahisiyle anlamlı ilişkisi bulunmayan kayıt.
- **Kardiyak:** takip edilen dergilerde görünse bile proje kapsamına girmeyen kardiyak
  cerrahi/kardiyoloji içeriği; varsayılan akışta gösterilmez.
- **Erişim incelemesi:** kaynak kaydı bulunmuş ancak içerik doğrulanamamış kayıt. Bu,
  bilimsel ilgi sınıfı değil, veri toplama durumudur.

Olgu, video, yorum ve klinik araştırma türleri ilgi sınıfıyla karıştırılmaz; her biri
ayrı yayın türü veya kayıt türü alanında tutulur. Bir makale yalnızca “akciğer kanseri”
ifadesi içerdiği için doğrudan sınıfına alınmaz; cerrahi karar veya sonuç bağı aranır.

### 3.3 Çalışma kartı

Kart, kaynağın desteklediği ölçüde şu alanları taşır: tasarım, örneklem, karşılaştırma,
birincil/ikincil sonlanımlar, ana sonuç, etki büyüklüğü ve güven aralığı, takip süresi,
veri dönemi ve sınırlılıklar. Kaynakta yoksa alanı doldurmak zorunlu değildir. Klinik
araştırma kayıtları makale kartı şemasına zorla sokulmaz; ayrı veri türüdür.

### 3.4 Taksonomi

Arayüzde sınıflandırma birbirinden ayrı eksenlerde tutulur:

| Eksen | Örnek değerler |
|---|---|
| İlgi | Doğrudan, Dolaylı, Konu dışı, Kardiyak |
| Yayın türü | Kılavuz, sistematik derleme/meta-analiz, RKÇ, gözlemsel, teknik/video, olgu, yorum, klinik dışı |
| Anatomik/klinik alan | Akciğer/torasik onkoloji, plevra, mediasten/timus, özofagus, hava yolu, göğüs duvarı, diyafram, travma, nakil, benign akciğer |
| Cerrahi yaklaşım | Açık, VATS, robotik, girişimsel bronkoskopi, genişletilmiş/CPB-ECMO |
| Tema | ERAS/perioperatif bakım, evreleme/tanı, multidisipliner onkoloji, dijital/AI, kalite/PRO, eğitim |
| Veri durumu | Özet var, açık tam metin var, yalnız başlık, erişim hatası |

Bir kayıt birden fazla konu/tema alabilir. Çoklu etiket sayaçları benzersiz yayın sayısı
gibi sunulmaz; sayıların toplama eşit olmadığı yerlerde arayüz bunu açıkça belirtir.

## 4. Hedef uygulama mimarisi

Arayüz ile tarama hattı tek ürünün parçalarıdır, ancak aynı dosyada birleştirilmez.
Geliştirme ve test edilebilirlik için her dosya bir sorumluluk taşır; hedef “tek dosya”
değil, tek kaynak doğrusu ve birbirine uyumlu, eksiksiz modüllerdir.

```text
project-root/
  README.md
  PROJE-PLANI.md
  package.json
  pnpm-lock.yaml
  src/                           # React/TypeScript arayüz
    App.tsx
    data.ts
    entries.ts
    types.ts
    search.ts
    components/
    styles.css
  pipeline/                      # Python tarama ve veri üretimi
    run.py
    config.py
    fetch.py
    net.py
    classify.py
    cards.py
    issue.py
    report.py
    llm.py                       # Python/Node köprüsü
    llm.mjs
    provider.mjs
    dergi_listesi.csv
  content/
    index.json
    issues/YYYY-MM-DD.json
    reports/YYYY-MM-DD.md
    memo/
  tests/
  pipeline/tests/
  tools/
  .github/workflows/             # elle tetiklenen Copilot bağlantı denemesi
```

Yayın dosyaları ile kaynak kodu aynı sürüm denetimli depoda tutulur. Python hattı şu an
standart kütüphaneyi kullanır; JavaScript bağımlılıkları `pnpm-lock.yaml` ile sabitlenir.
Ara dosyalar (`pipeline/.work`, `pipeline/.cache`), API anahtarları, tarayıcı profilleri
ve hasta verisi depoya konmaz. `content/memo/` yalnızca hassas olmayan karar belleği için
kullanılır.

### İşleme sırası

`kaynak tarama → tekilleştirme → kaynak/metin doğrulama → ilgi ve taksonomi →
çalışma kartı → sayı bütünlüğü doğrulama → statik site derlemesi → yayın`

Tarama, model sağlayıcısı, veri şeması ve kullanıcı arayüzü ayrı modüllerdir. Ağ
istemcileri bekleme/yeniden deneme ve hız sınırı uygular; API hatası kaynak durumunda
görünür kalır. Aynı kayıt tekrar geldiğinde PMID, DOI veya NCT kimliğiyle tekilleştirilir.

### Kalıcı veri ve sayı değişmezleri

- Sayı dosyaları tarihle adlandırılır; arşiv dizini aynı commit içinde güncellenir.
- Her tarama kaydı tam bir sınıflandırma durumuna sahip olmalıdır.
- Özet sayaçları kayıt kümelerinden üretilir; elle yazılmış sayaç tutulmaz.
- Her kayıt için kaynak URL'si, alınma zamanı, erişim biçimi ve mümkünse PMID/DOI/NCT
  saklanır.
- Model belleği gerekiyorsa yalnızca sürümlenebilir, hassas olmayan karar alanlarını
  tutar. Kaynak özetlerinin kopyası veya kişisel veri bellek dosyasına yazılmaz.
- Kısmi/başarısız tarama tam başarı gibi yayımlanmaz; workflow başarısız olur ve hata
  özeti üretir.

## 5. Bilgisayardan bağımsız otomasyon

### Günlük makale görevi

GitHub Actions her gün UTC 09:00'da (Türkiye saati UTC+3 iken 12:00) çalışacak şekilde
planlanır. Zamanlayıcı UTC kullanır; Türkiye saat kuralı değişirse cron yeniden
değerlendirilir. `workflow_dispatch` ile elle çalıştırma ve tarih/pencere girdisi de
bulunur.

Günlük akış: son 24 saatin yeni PubMed girişlerini tara → önceki günlerle kayan 7 günlük
arşiv penceresini birleştir → sınıflandır ve sayı oluştur → test/şema/sayaç kontrolleri →
site derlemesi ve yayın. Sınır tarihleri örtüşmeli taranır, çünkü PubMed indeksleme
gecikmesi ve API güncellemeleri olabilir.

`--persistent-scan` ilk taramada yedi günlük pencereyi alır; sonraki koşularda
son başarılı taramadan itibaren pencere içindeki eksik günleri tamamlar. Durum
`content/state/scan.json` içinde tutulur; kaynak hatasında yeni durum kaydedilmez.

### İki haftalık klinik araştırma görevi

ClinicalTrials.gov taraması `scan_trials` aşamasına ayrılmıştır. Tam günlük çalışmada son
başarılı taramanın üzerinden en az 14 gün geçince yeniden çalışır; tarih ve kayıtlar
`content/state/trials.json` içinde saklanır. Son tarama ve kaydın son güncelleme tarihi
yeni sayılarda gösterilir.
Bu durum dosyası otomasyonda sonraki koşuya taşınmalıdır; Actions henüz kurulmamıştır.

### GitHub Actions iş akışı

`pages.yml`, varsayılan dala yapılan kullanıcı değişiklikleri veya elle tetikleme için
Pages yayınını hazırlar. Henüz varsayılan dala aktarılmadı veya canlıda denenmedi.
Aşağıdaki günlük pipeline ve kendi çıktısının yayını ayrıca kurulmalıdır.

1. Tek bir pipeline workflow'u hem zamanlanmış hem elle tetiklenir.
2. Python ve Node sürümleri sabitlenir; JavaScript bağımlılıkları kilit dosyasından
   `--frozen-lockfile` ile yüklenir.
3. Öncelikli hedef Copilot CLI ve GitHub kullanım hakkıdır; alternatif API sağlayıcıları
   isteğe bağlı kalır. Entegrasyon henüz yapılmadı; loglara gizli bilgi yazdırılmaz.
4. Kaynak kodu ve oluşturulan içerik test edilir, ardından statik çıktı hazırlanır.
5. Workflow içerik değişikliklerini aynı depoya commit eder ve ürettiği artifact'i
   GitHub Pages'e yayımlar. `GITHUB_TOKEN` ile yapılan bir push başka bir workflow'u
   otomatik tetiklemediğinden deploy, o push'un tetiklediği ayrı bir workflow'a
   bırakılmamalıdır.
6. Tekrarlanan aynı tarih koşuları için concurrency grubu kullanılır. Çakışan koşular
   aynı sayı dosyasını ezmemelidir.
7. Başarısız kaynak veya bozuk sayı durumunda yayın atlanır. Kullanıcı tercihine göre
   LLM başarısız olursa, açıkça işaretlenmiş ham kaynak kayıtları yayımlanabilir.
   `--raw` ham sayı ve uyarıyı üretir; hata durumunda otomatik geçiş ve yayın
   henüz bağlanmadı.

Gerekli izinler en az düzeyde tutulur: içerik commit'i için `contents: write`, GitHub
Pages yayınlama için `pages: write` ve `id-token: write`. Secrets yalnızca gereken
workflow/job adımına açılır.

## 6. Yayın ve alan adı

### Önerilen sıra

1. **İlk hedef: GitHub Pages + GitHub Actions.** Kod, arşiv, zamanlama ve yayın tek yerde
   yönetilir; statik Vite sitesi ek uygulama sunucusu istemez.
2. **Yedek: Cloudflare Pages.** Özel depo/alan adı veya CDN ihtiyacı belirginleşirse
   aynı `dist/` çıktısı bağlanabilir. Günlük veri üretimi yine Actions'ta kalabilir.
3. **Vercel:** teknik olarak mümkündür ancak bu statik iş akışına ek faydası netleşmeden
   ikinci bir platform ve yetki alanı eklenmemelidir.

Özel alan adı ilk yayın doğrulandıktan sonra alınır/bağlanır. Canonical, Open Graph ve
site içi depo bağlantıları tek yapılandırma değerinden üretilmeli; sağlayıcı alan adı
kaynak dosyalara yayılmamalıdır.

Yayımdan sonra duman testi masaüstü ve mobil genişlikte sayfanın açıldığını, Türkçe
harflerle arama yaptığını, kart açmayı ve sıfır olmayan sonuç sayısını doğrular. Test
başarısızsa yeni içerik yayına çıkmış kabul edilmez.

## 7. Model sağlayıcısı ve maliyet

Model bağlantısı OpenAI uyumlu ortak arayüz arkasında tutulur. `openai`, `gemini` veya
`custom` sağlayıcı değişkenlerle seçilebilir. Sağlayıcı/anahtar bulunmazsa iş açık hata
ile durur; sağlayıcıya özgü yerel çalışma ortamı varsayılmaz.

Kullanıcı, öncelikle Copilot hakkının Actions'ta kullanılmasını ve ilave maliyetten
kaçınılmasını tercih etti. GitHub, kişisel depoda Actions içindeki Copilot CLI
kullanımını depo sahibinin Copilot hakkına yazar; mevcut hak ve harcama sınırı ayrıca
doğrulanmalıdır. Copilot CLI desteği mevcut sağlayıcı arayüzüne henüz eklenmedi.

Gizli değişkenler:

- `LLM_PROVIDER`
- `OPENAI_API_KEY` veya `GEMINI_API_KEY`; özel uç nokta için `LLM_BASE_URL` ve gerekirse
  `LLM_API_KEY`
- `MODEL_FAST`, `MODEL_DEEP`, `CONC`

Modeller, API uç noktaları ve fiyatlar değişebileceği için gerçek kullanım öncesi güncel
dokümantasyondan doğrulanır. İlk test birkaç kayıtla yapılır; başarısızlık ve kota
durumunda otomasyon kontrollü biçimde durur. Her koşu süre, başarılı/başarısız kayıt
sayısı, kaynak çağrısı ve yaklaşık model maliyeti raporlar. API anahtarı tarayıcı
koduna, Vite `VITE_*` değişkenine veya üretilen JSON'a konmaz.

## 8. Test ve kabul ölçütleri

### Birim/entegrasyon

- Tarih penceresi, ISSN eşleme, kaynak hatası ve PMID/DOI/NCT tekilleştirme.
- İlgi ve yayın türlerinin ayrı tutulması; her kayıt kümesinin sayaçlarla uyuşması.
- Eksik özet, eksik alan, iki dilde başlık ve Türkçe karakterli arama.
- ClinicalTrials için ilk kayıt/sonuç tarihi, durum değişimi ve 14 günlük planlama.
- Gizli anahtar bulunmadığında açık hata; 401/403/kota hatalarında yanlış başarı yok.

### Yayın öncesi

- `stats.scanned` ile ayrık kayıt sınıflarının toplamı eşit olmalı.
- DOI/PMID/NCT yinelenmesi ve kaynak URL'si eksik kayıtlar raporlanmalı.
- Kartlardaki sayısal iddialar kaynak örneklemiyle karşılaştırılmalı.
- TypeScript tür denetimi, Python testleri, arama testleri ve üretim derlemesi geçmeli.
- Duman testi konsol/ağ hatası, boş liste ve mobil taşma kontrolü yapmalı.
- Canlı sayfada kaynak/güncelleme zamanı ve ClinicalTrials son kontrol tarihi görünmeli.

## 9. Uygulama sırası

### Aşama 1 — Çalışır depo

- Dosyaları hedef dizin yapısına yerleştir, eksik kaynak dosyalarını tamamla.
- `package.json`, kilit dosyası ve Python bağımlılık tanımını oluştur.
- Yerel kurulum, test ve build'i temiz bir ortamda doğrula.

**Bitti ölçütü:** yeni bir bilgisayarda yalnız kurulum yönergesiyle test ve build geçer.

### Aşama 2 — Tek ve doğrulanabilir tarama hattı

- Dergi CSV'sini tek doğru kaynak yap; tarihli sorgu, API hata günlüğü ve tekilleştirme
  ekle.
- Günlük makale taramasını ClinicalTrials işinden ayır.
- Kayıt/sayı şema doğrulamasını fail-closed hale getir.

**Bitti ölçütü:** tekrar çalıştırma aynı kaydı çoğaltmaz; eksik tarama başarı gibi görünmez.

### Aşama 3 — Statik site ve arşiv

- Tek akış, sayı seçici, arama, temel filtreler, mobil ve erişilebilir kartlar.
- Sayı JSON'u arayüz veri şemasıyla uyumlu; arşiv sayfaları tembel yüklenir.

**Bitti ölçütü:** örnek sayı ve boş sayı ile testler geçer, mobilde yatay taşma yoktur.

### Aşama 4 — Bilgisayarsız planlı görev

- Günlük makale ve iki haftalık ClinicalTrials kurallarını Actions'a ekle.
- Secrets, en az izin, aynı depoya commit, hata özeti ve eşzamanlılık kilidi.

**Bitti ölçütü:** elle tetiklenen uçtan uca koşu içerik üretir, doğrular ve yayımlar.

### Aşama 5 — Canlıya geçiş

- GitHub Pages'i birincil hedef yap; canlı smoke test ve kaynak güncelleme göstergesi.
- İki haftalık deneme boyunca başarı, süre, maliyet ve kaynak kapsamasını izle.
- Sonra özel alan adı, bülten veya alternatif CDN ihtiyacını kararlaştır.

**Bitti ölçütü:** iki haftalık deneme boyunca bilgisayar kapalıyken görevler başarılı
çalışır ve yayınlanan sayıların tamamı doğrulanabilir.

## 10. Bu deponun mevcut durumu

Bu depo; React/TypeScript statik arayüzünü, Python/Node tarama hattını, örnek sayı ve
rapor arşivini, dergi envanterini ve birim testlerini içerir. Geçici `pipeline/.work`
çıktıları depoya alınmaz. Eski tarihli ve birbiriyle çelişen görev/yayın notları güncel
karar olarak kullanılmamalıdır; bu belge tek plan kaynağıdır.

Bu çalışma alanında kilitli JavaScript bağımlılıkları kuruldu ve `VITE_SITE_URL` yerel
değeriyle `pnpm check` geçti. Kontrol ortamı Node 26 ve Python 3.15 kullandığından,
önerilen Node 22/Python 3.12 sürüm çiftinde ayrıca doğrulanmalıdır. Derlemede 700 KB
üzerindeki arşiv parçası için boyut uyarısı sürmektedir; gzip boyutu 150 KB civarındadır.

Henüz tamamlanmamış işler:

- Temiz kurulum ve bütün test/build zincirini önerilen Node 22/Python 3.12 sürümlerinde
  doğrulamak.
- Copilot CLI entegrasyonunu ve başarısız olduğunda açıkça işaretlenmiş ham kayıt
  alternatifini uygulamak ve doğrulamak.
- GitHub Actions workflow'larını, gerekli Secrets ve en az yetki izinleriyle kurmak.
- GitHub Pages yayınını ve canlı duman testini yapılandırıp doğrulamak.

Yayın klasöründe Pages/Release iş akışı veya dış hizmet kurulumu bu aşamada bulunmaz.
Önce yerel doğrulama, sonra test amaçlı elle tetiklenen Actions koşusu, en son zamanlama
ve herkese açık yayın sırası izlenmelidir.
