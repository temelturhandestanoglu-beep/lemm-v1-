# Lemmylevni 1.1.4 — temiz derleme ve teslim

Bu tarif, mühürlü tam 1.1.3 paketini taban alır. C1, C2 ve C3 kullanıcının düzeltilmiş talimatıyla kabul edildi; C4'ün kabul edilmiş uygulaması korunur. Önceki ret ve durdurma kanıtları tarihsel kayıttır. Güncel kabul, aynı son kaynakta yeniden çalıştırılan testlerden ayrıdır.

## Sabit girdiler

- Kaynak tabanı: `89d2bd934c325ad486161dc25aedabfd2e3c32d0`; tree `ff0b7b071f729e697ae184292abfe79d776cefbc`.
- Çalışma dalı: `work/lemmylevni-1.1.4`; derleme öncesi tüm dosyalar commit edilmiş ve çalışma ağacı temiz olmalıdır.
- 1.1.3 tam ZIP SHA-256: `f6863aa078399ecebcbd6e2dafb28c314266ad01173439abbc2a79a8a2ebdf7f`.
- Sürüm: `1.1.4`; PE sayısal sürümü `1.1.4.0`; etiket `release-1.1.4`.
- Araç zinciri: `packaging/toolchain/README.md` ve kilitli dosyalar. Yeni nesne önbelleği veya başka derlemeden nesne taşıması kullanılmaz.
- C4 sıfır renk sadakati referansı gerçek 1.1.3 shader RED çalıştırmasının çıktısıdır; 524.288 bayt, SHA-256 `76c57dcd17cd341af4d84a5c5e47962e82c77f3d9bb4836df524938e143b799c`.

## Çalıştırma sırası

1. `run_cpu.py --repo ... --revision ... --out ...` ile mevcut workflow'un 53 grubunu eksiksiz çalıştır. Workflow listesi ve test beklentileri değiştirilmez.
2. `run_items.py --repo ... --revision ... --terminal ... --out ... --dxc ... --icd ... --baseline-chroma-zero ... --execute` ile C1–C4 ve sürüm testlerini aynı temiz commit üzerinde çalıştır. Terminal girdisi gerçek karar commit'lerini ve commit içindeki tarihsel kanıtların SHA-256 değerlerini içerir; `items.schema.json` biçimi tanımlar. Başarı bayrağı eksik vaka, başarısız komut veya yanlış hash'i geçerli kılmaz.
3. `run_native.py --repo ... --revision ... --tools-root ... --cpu ... --items ... --out ... --execute`: dokuz tarif, on owned PE rolü, tümü yeni çıktı klasörleri. Beklenen 349 derleyici çağrısı, çekirdeğin 285 kaynak birimi ve PCH'sini de içerir. Üçüncü taraf ikililer veya statik kütüphaneler burada kaynak derlenmiş sayılmaz.
4. `release.py assemble` aynı kaynak/test/derleme kanıtlarını doğrular; 1.1.3'ten yalnız izin verilen owned PE dosyalarını, kurucu mühür/metadata dosyalarını ve belgeleri değiştirir. Eski `1.1.3-OKU.md`, `release113-evidence.json`, modeller ve üçüncü taraf dosyalar korunur.
5. Son mühürlü adayda `test_install.py --base ... --base112 ...` ile 18 senaryo/72 gerçek PowerShell işlemi çalıştır. `--base`, daima 1.1.3 koruma tabanıdır; 1.1.2 ayrı yükseltme girdisidir. Her yükseltme kendi tam önceki sürümüne geri alınır.
6. `test_installer_defaults.py` ile 32 varsayılan/profil sınırını son paket üzerinde çalıştır. Son kabulde `--apply-draft-adapter` kullanılmaz; rapor `adapter_applied=false` olmalıdır.
7. `release.py archive` ve `release.py source`, tam paket ve normal kaynak ZIP'ini üretir; tüm üyelerin boyut, mod ve SHA-256 değerlerini ZIP'ten yeniden okuyarak doğrular. `SHA256SUMS.txt` gerçek son ZIP'lerden üretilir. Çıktılar `Lemmylevni-1.1.4-Tam.zip`, `Lemmylevni-1.1.4-Kaynak.zip`, `SHA256SUMS.txt`, `1.1.4-OKU.md` olur.

Tam seçenekler her komutun `--help` çıktısındadır. Çıktılar kaynak ağacının dışında, yeni dizinlerde tutulur. `--execute` almayan native/item çağrıları yalnız plan üretir; ürün doğrulaması sayılmaz.

## Yeni ayarlar

| Bölüm | Anahtar | Varsayılan |
| --- | --- | --- |
| DlssNr | NrPresentWaitCapMs | 100 |
| DlssNr | NrChromaFidelity | 0 |
| Menu | LemmylevniStatusLine | false |

Kurucu yalnız eksik anahtarı ekler. Boş veya özel mevcut değerler, kullanıcı dosyaları ve XeMFG profilleri korunur. C1'de 4000 değeri eski 1.1.3 kod yolunu kullanır; C4'te sıfır değeri taban çıktısıyla aynıdır. C2 ölçümü Insert → MFG telemetri ve gecikme → 60 saniyelik ölçüm başlat yolundadır; çıktı logla aynı klasörde `Lemmylevni-Olcum-*.txt` dosyasıdır.

## Kanıt sınırı

CPU testleri, yazılım Vulkan çalıştırması, Linux PowerShell kurulum işlemleri, Windows hedefli çapraz derleme ve gerçek Windows/GPU/oyun çalıştırması ayrı sonuçlardır. Bu tarifin bulunması derleme veya oyun başarısı kanıtı değildir. Son rapor gerçek komut ve dosya hash'lerinden üretilir. Windows/GPU/oyunda test edilmedi; performans veya kararlılık sonucu verilmez.

GitHub yama dalı kurtarma kaydıdır; kaynak commit'inin normal git push ile yayımlandığını göstermez. Yeni bundle/base64 üretilmez; varsayılan dala dokunulmaz. `Ekler/` içeriği nedeniyle tam paket herkese açık paylaşılmaz.
