# Vercel yayını (toraks)

Site iki yerde yayınlanır: Manus (`https://toraks.manus.space`) ve Vercel (`https://toraks.vercel.app`). İki yayın ayrı yürür; biri diğerini etkilemez.

## Kurulum durumu

| Öğe | Değer |
| --- | --- |
| Vercel takımı | `ofs8` (`team_vgpl4Q43IybF7n8rboYCPS5u`) |
| Proje | `toraks` (`prj_v2InhgFDX7HxTuKw36WKdMpEtrpl`) |
| Üretim adresi | https://toraks.vercel.app |
| Yayın türü | Statik dosya yüklemesi (derleme Vercel'de yapılmaz, `dist/` olduğu gibi yüklenir) |
| Bağlantı dosyası | `.vercel/project.json` (depoya girmez, `.gitignore` içinde) |
| Token | `pipeline/.work/vercel.token` (600 izin, depoya girmez) veya `VERCEL_TOKEN` ortam değişkeni |

## Günlük akış

`bash pipeline/run_daily.sh` çalıştırıldığında sırasıyla:

1. Son 24 saat taranır, sayı üretilir (`python3 pipeline/run.py --cadence daily --report`).
2. `pnpm build` ile `dist/` yeniden derlenir.
3. `pipeline/deploy_vercel.sh` çalışır: `dist/` içeriği `.vercel/output/static` altına kopyalanır, `vercel deploy --prebuilt --prod` ile `toraks` projesine yüklenir.
4. Yükleme başarısız olursa günlük akış durmaz; hata `pipeline/.work/run.log` dosyasına yazılır.

Dağıtımı tek seferlik kapatmak için: `VERCEL_DEPLOY=0 bash pipeline/run_daily.sh`.
Yalnızca yayını yenilemek için: `pnpm build && bash pipeline/deploy_vercel.sh`.

## Neden Git bağlantısı değil

Vercel projesi depoya bağlanmadı; çünkü Vercel hesabında GitHub "Login Connection" tanımlı değil ve API `Failed to link ... You need to add a Login Connection` hatası veriyor. Bu bağlantı yapılırsa proje depoya bağlanabilir ve her `git push` sonrası Vercel kendi derlemesini yapar; o durumda `deploy_vercel.sh` adımı gereksiz olur.

Bağlantı kurulursa izlenecek yol:
1. https://vercel.com/account/login-connections → GitHub → Connect.
2. Vercel panelinde proje ayarlarından Git deposu bağlanır (`omerfaruksa/toraks-makale-takibi`, üretim dalı `main`).
3. Çerçeve `Vite`, çıktı klasörü `dist`, derleme komutu `pnpm build` olarak ayarlanır.
4. `run_daily.sh` içindeki Vercel adımı `VERCEL_DEPLOY=0` ile kapatılır; güncelleme yalnızca depoya itme ile akar.

## Sınırlar ve notlar

- Ücretsiz (Hobby) plan: ticari olmayan kullanım, aylık 100 GB bant genişliği ve 100 dağıtım/gün sınırı. Günlük tek dağıtım bu sınırların çok altında.
- Üretim adresi herkese açıktır; önizleme dağıtımları Vercel kimlik doğrulaması ister.
- `dist/` her gün yeniden derlendiği için eski sayı dosyaları da yüklenir; sayı başına yaklaşık 0,5-1 MB JS parçası oluşur.
- Yayın doğrulaması: `python3 /home/ubuntu/skills/literature-tracking-site/scripts/smoke_site.py --url https://toraks.vercel.app/ --search gogus`.
