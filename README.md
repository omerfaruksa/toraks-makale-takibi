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

GitHub Pages yayını kullanıcı isteğiyle kapatılmıştır. `.github/workflows/daily.yml` günlük ham kaynak taramasını sürdürür; siteyi yayımlamaz.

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

Desteklenen LLM sağlayıcıları `openai`, `gemini`, `anthropic` ve OpenAI uyumlu `custom` uç noktalarıdır. Claude için `LLM_PROVIDER=anthropic`, `ANTHROPIC_API_KEY` ve Claude ile uyumlu `MODEL_FAST` ve `MODEL_DEEP` değerleri gerekir. Bu sağlayıcı desteği günlük otomasyona veya Copilot yedeğine henüz bağlı değildir. Örnek PowerShell ayarı:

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

`--raw` seçeneği AI aşamalarını atlayarak kayıtları açıkça **sınıflandırılmadı** etiketiyle sayı dosyasına koyar. Kaynak taraması eksikse ham sayı da üretilmez. Kalıcı ham tarama durumunda özet metinleri saklanmaz.

Günlük iş akışı Türkiye saatiyle 07.00'de veya elle çalışır; son mevcut sayıdan bugüne kadar eksik sayıları sırayla üretir. Mevcut sayıları değiştirmez. Başarılı tarama durumunu `content/state/` altında saklar ve güncellemeleri varsayılan dala kaydeder; Pages yayınını tetiklemez. Kaynak hatası, tutarsız durum veya başka bir değişiklikle çakışma halinde güncelleme yapılmaz; hata GitHub Actions'ta görünür. GitHub Actions zamanlamaları gecikebilir; kesintiden sonraki çalıştırma eksik sayıları tamamlamayı dener.

Günlük otomasyon yapay zekâ kullanmaz. `pipeline/copilot_titles.py` Copilot ile başlık çevirisi ve sınıflandırma için hazırlanan deneysel bir çalışmadır; toplu canlı denemesi tamamlanmadığı için iş akışına bağlı değildir. Eksik değerlendirmeler sınıflandırılmamış olarak korunur.

Copilot kullanımı, `COPILOT_GITHUB_TOKEN` sırrına bağlı hesabın kullanım hakkını tüketir. Etkinleştirmeden önce toplu deneme ve harcama sınırının doğrulanması gerekir.

Dört ScienceDirect RSS akışında kayıt düzeyinde standart tarih bulunmadığı ve yayıncı kullanım koşullarında metin/veri madenciliğiyle ilgili haklarını saklı tuttuğu için bu akışlar otomatik kullanılmaz. Bunun yerine bu dergiler için Crossref'ten yalnız üst veri istenir. Crossref kapsamı RSS ile aynı olmak zorunda değildir; bazı kayıtlar gecikebilir veya eksik kalabilir.

## Sonraki yayın sırası

Yapay zekâ destekli sınıflandırma, maliyet ve güvenilirlik doğrulandıktan sonra ayrıca değerlendirilebilir. Geçmiş tarihler bugünkü kaynak verilerinden oluşturulduğunda o tarihlerde görülen sürümlerle birebir aynı olmayabilir.
