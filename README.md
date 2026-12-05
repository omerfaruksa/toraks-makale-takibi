# Göğüs Cerrahisi Literatür Takibi

Göğüs cerrahisi makalelerini günlük izlemek, seçili dergileri ISSN envanteriyle taramak ve doğrudan ilgili çalışmaları Türkçe çalışma kartları halinde sunmak için statik bir site ve veri hattı. ClinicalTrials.gov takibi iki haftalık ayrı bir güncelleme olarak planlanmıştır.

Bu proje literatür keşif ve okuma aracıdır; klinik karar desteği veya hasta takibi değildir. Hasta verisi toplamaz, makalelerin telifli tam metnini yeniden yayımlamaz. Güncel kapsam, doğruluk ilkeleri ve uygulama yol haritası için [PROJE-PLANI.md](./PROJE-PLANI.md) tek başvuru kaynağıdır.

## Mevcut içerik

- `src/`: React, TypeScript ve Vite ile hazırlanmış arayüz; makale akışı, arama, filtreler ve sayı arşivi.
- `pipeline/`: PubMed, ClinicalTrials.gov ve desteklenen RSS/Crossref kaynakları için Python/Node tarama ve üretim hattı.
- `pipeline/dergi_listesi.csv`: izlenen dergilerin makinece okunabilir envanteri.
- `content/issues/`, `content/reports/`: örnek sayı ve rapor arşivi.
- `content/memo/`: hassas olmayan sınıflandırma/kart kararlarını yeniden kullanmaya yarayan model belleği.
- `pipeline/.work/`, `pipeline/.cache/`: geçici çalışma ve ağ önbellekleri; depoya eklenmemelidir.

GitHub Pages için `.github/workflows/pages.yml` yayın akışı hazırlanmıştır; varsayılan dala aktarılması ve depo ayarlarında Pages kaynağının **GitHub Actions** seçilmesi gerekir. Henüz canlı yayın veya günlük tarama zamanlaması kurulmuş değildir. Copilot için gerekli `COPILOT_GITHUB_TOKEN` depo sırrının adı tanımlıdır; yetkisinin ve çalışmasının gerçek bir Actions koşusunda doğrulanması gerekir.

## Yerel kurulum ve kontroller

Gerekenler: Node.js 22, pnpm 10, Python 3.12. Bağımlılık kurulumu ve derleme:

```powershell
pnpm install --frozen-lockfile
$env:VITE_SITE_URL = "http://localhost:3000"
pnpm check
pnpm dev
```

Site yerel geliştirme sunucusunda `http://localhost:3000` adresinde açılır. `pnpm check`, TypeScript denetimini, arama testlerini, Python birim testlerini ve üretim derlemesini çalıştırır. Python tarama kodu yalnızca standart kütüphaneyi kullanır; Node tarafında LLM çağrısı için `node` çalıştırılabilir olmalıdır.

## Tarama hattı

PubMed için isteğe bağlı NCBI API anahtarı `NCBI_API_KEY` ortam değişkeninden okunur. GitHub Actions kurulduğunda bu anahtar aynı adlı depo sırrı olarak tanımlanmalı ve yalnızca tarama adımına aktarılmalıdır. Anahtar yoksa tarama anahtarsız devam eder; her iki durumda mevcut istek hızı ihtiyatlı biçimde sınırlıdır. Anahtarları kaynak koda, `VITE_*` değişkenlerine veya sohbet mesajlarına koymayın.

Yapay zekâ destekli tam tarama bir LLM sağlayıcısına ait API anahtarı ve harici kaynaklara ağ erişimi gerektirir; ilk çalıştırma ücret/kota doğurabilir.

Desteklenen LLM sağlayıcıları `openai`, `gemini` ve OpenAI uyumlu `custom` uç noktalarıdır. Örnek PowerShell ayarı:

```powershell
$env:LLM_PROVIDER = "openai"
$env:OPENAI_API_KEY = "<anahtarınızı güvenli biçimde girin>"
$env:MODEL_FAST = "<sağlayıcınızda mevcut hızlı model>"
$env:MODEL_DEEP = "<sağlayıcınızda mevcut güçlü model>"
python pipeline/run.py
```

Model adları sağlayıcıya göre değiştiğinden örnek değerler sabitlenmemiştir; kullanılabilir modelleri ve fiyatı sağlayıcıdan doğrulayın. Alternatif olarak `GEMINI_API_KEY` veya `LLM_BASE_URL`/`LLM_API_KEY` kullanabilirsiniz. Üretim sayılarını oluşturan komutlar ve kapsam sınırlamaları için `PROJE-PLANI.md`'ye bakın.

## Otomasyon hazırlığının durumu

ClinicalTrials.gov artık ayrı `scan_trials` aşamasıdır. Tüm aşamalar çalıştırıldığında son başarılı taramadan 14 gün geçmişse tekrar taranır; yeni ve sonuç bildirilmiş çalışmaların yanında güncellenen kayıtlar da aranır. Uzun kesintilerde son başarılı taramadan itibaren yeniden tarama yapılır. Son durum `content/state/trials.json` dosyasında korunur. Yalnız klinik araştırma taraması `python pipeline/run.py --stages scan_trials` ile elle çalıştırılabilir. Bu durum dosyası sonraki çalıştırmalara taşınmalıdır.

`python pipeline/run.py --stages scan --persistent-scan` kaynak taraması için kalıcı durum kullanır: ilk seferde son yedi gün taranır, sonraki çalıştırmalarda son başarılı taramadan itibaren kayan pencere içindeki eksik günler tamamlanır. Son başarılı PubMed ve Crossref/RSS durumu `content/state/scan.json` içinde tutulur; kaynak hatası durumunda yeni durum kaydedilmez. Dosya çalıştırmalar arasında taşınmalıdır. Bu komut tek başına sayı üretmez veya siteyi yayımlamaz.

`--raw` seçeneği AI aşamalarını atlayarak kayıtları açıkça **sınıflandırılmadı** etiketiyle sayı dosyasına koyar. Kaynak taraması eksikse ham sayı da üretilmez. Bu seçenek henüz Copilot hatasına otomatik bağlanmadı ve tek başına siteyi yayımlamaz.

GitHub Agentic Workflows için elle tetiklenen `copilot-connection-check` bağlantı denemesi hazırlandı; gerçek Actions koşusu yapılmadı. Bu deneme modeli kullanır ve Copilot hakkını tüketebilir. Copilot'un mevcut tarama hattına bağlanması ve otomatik ham kayıt geçişi henüz kurulmadı. Mevcut AI destekli tam tarama hâlâ yukarıda anlatılan bir LLM API sağlayıcısı gerektirir.

Dört ScienceDirect RSS akışında kayıt düzeyinde standart tarih bulunmadığı ve yayıncı kullanım koşullarında metin/veri madenciliğiyle ilgili haklarını saklı tuttuğu için bu akışlar otomatik kullanılmaz. Bunun yerine bu dergiler için Crossref'ten yalnız üst veri istenir. Crossref kapsamı RSS ile aynı olmak zorunda değildir; bazı kayıtlar gecikebilir veya eksik kalabilir.

### İsteğe bağlı Manus API denemesi

`manus-pilot.yml` yalnızca elle tetiklenir ve iki uydurma başlıkla **tek bir** Manus Lite görevi oluşturur; gerçek makaleler, depo içeriği veya kişisel veriler gönderilmez. Görev özeldir ve varsayılan bağlı servisler kapatılır. Manus API anahtarı yine de geniş yetkilidir; kullanıcı hesabında etkin olan beceriler Manus tarafından varsayılan olarak yüklenebilir. Deneme tarama veya yayın hattına bağlı değildir.

Çalıştırmak için önce kodun varsayılan dala aktarılması, ardından GitHub Actions Secrets içine `MANUS_API_KEY` eklenmesi gerekir. GitHub Actions'ta **Manus API pilot → Run workflow** seçilir. Her tetikleme yeni bir görev açar ve kredi tüketebilir; sabit bir kredi üst sınırı garanti edilmez. Sonuçta görevin bildirdiği kredi kullanımı gösterilir. Zaman aşımında görev durdurulmaya çalışılır; çalıştırma aniden kesilirse veya durdurma başarısız olursa Manus hesabından görevin hâlâ çalışıp çalışmadığını kontrol edin.

Yeni oluşturulan bir görev, henüz başlamadan `waiting` durumunda görünebilir. Deneme yalnızca bir durum olayı gerçekten girdi veya onay beklendiğini bildirirse işlemi durdurmaya çalışır; otomatik onay vermez. İlk başarısız denemenin bekleme nedeni ve kredi kullanımı bilinmiyor; tekrar çalıştırmadan önce Manus hesabından kontrol edin.

## Sonraki yayın sırası

Önce Copilot entegrasyonu ve açıkça etiketlenmiş ham kayıt seçeneği; ardından GitHub Actions'ta elle tetiklenen ve doğrulanan uçtan uca koşu; son olarak günlük zamanlama ve GitHub Pages yayını. Cloudflare Pages özel depo/alan adı veya CDN ihtiyacı doğarsa alternatif olabilir. Canlıya geçiş hesap/izin ayarları gerektirir ve bu depo kopyası bunları kendiliğinden yapılandırmaz.
