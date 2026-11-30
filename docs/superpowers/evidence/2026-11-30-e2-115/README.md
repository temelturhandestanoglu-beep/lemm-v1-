# E2 — F5 kararsızlığında otomatik FFX geçişi

E2 üretim uygulaması, hedef RED/GREEN ve tam kanonik CPU kabulü tamamlandı. Son CPU sonucu **53/53**, başarısız ve atlanan grup **0**, kaynak değişikliği **0**. Bu kayıt E2 aşamasına aittir; son 1.1.5 sürüm paketinin doğrulaması değildir.

Taban commit: `cb755caca94290c42fbb71cdf4caa08331b8bd82`.

Test edilen geçici aday: `70a12e6dacd066bac0ab513c12480ed9a316cafe`; ağaç `f8ef79534674bd021a60606a9420f2c048b61016`. Kanıt belgeleri testler bittikten sonra eklendi. Son E2 commit'inin ebeveyni ve uzak yayını kök ajan tarafından yönetilir.

## Sonuçlar

| Denetim | Sonuç |
|---|---|
| Gerçek eski Context ile RED | Beklenen exit 1; karar 240 sonrasında sayaç 0, kare 241'de F5 |
| Kaynak sözleşmeleri | 5/5 |
| C++ politika birimleri | 7/7 |
| Aday safety vakaları | 69/69 |
| Taban safety vakaları | 68/68 |
| Ham kapalı çıktı karşılaştırması | 68/68 bayt ve SHA-256 eşit |
| C1 mevcut vakalar | 12/12; 126/126 kapalı karşılaştırma |
| C3 mevcut vakalar | 20/20 |
| Son tam CPU koşusu | 53/53; exit 0; 1162,727 saniye |

Açık vakada 240 sayılabilir kararın 120'si reddedildi. Sayaç 239. kararda 0, 240. kararda 1; 241. karede mevcut sağlayıcı seçimi FFX'e geçti. Sonraki 600 karede ek geçiş veya salınım yok. **Toplam geçmiş reseti 7:** 1 `ProviderReinit` reseti ve 6 mevcut FFX ısınma reseti.

Kapalı 68 vaka, 50 özgün safety vakası, 17 B1 vakası ve 1000 karelik kapalı E2 akışından oluşur. B1 legacy dizisi her iki tarafta da `10111011101101111011101110111011`. Raw loglardan alan silinmedi veya çıktılar sonradan normalleştirilmedi. İki derlemede yalnız test Queue'sunun tanısal prefix süresi aynı 1 ns sınır saatini kullanır; üretim zamanlaması değişmedi.

## Kanıta giriş

| Yol | İçerik |
|---|---|
| [E2-report.md](E2-report.md) | Tam uygulama, hazırlık ve doğrulama raporu; 28 değişen kod/test dosyası |
| [review/E2-independent-review.md](review/E2-independent-review.md) | Bağımsız incelemenin aynen korunmuş raporu |
| [red/result.json](red/result.json) | Anlamlı özellik RED'i; derleme hatasıyla karıştırılmaz |
| [red/open-case.log](red/open-case.log) | Gerçek eski Context'in F5'te kaldığı açık vaka |
| [green/result.json](green/result.json) | İlk hedef GREEN ve bütün 68 karşılaştırma |
| [green/open-case.log](green/open-case.log) | Sayaç, sağlayıcı, reset ve 600 kare sonuçları |
| `green/parity/baseline/`, `green/parity/candidate/` | Yeniden hashlenmiş 68 + 68 ham çıktı dosyası |
| `green/unit/` | Yedi C++ birim vakasının derleme/çalıştırma logları |
| `fixtures/` | RED/GREEN'de gerçekten derlenen C++ çeviri birimleri ve derleme kayıtları; ikili dosya içermez |
| `regressions/` | C1/C3 sonuçları ve C3 vaka logları |
| [cpu-first/results.json](cpu-first/results.json) | İlk tam koşu: 52/53; tek HEAD bağlama hatası |
| [cpu-environment-abort/environment-interruption.json](cpu-environment-abort/environment-interruption.json) | Kesilen koşunun durdurma kaydı |
| [cpu-final/results.json](cpu-final/results.json) | Son tam koşu: 53/53, kaynak değişmedi |
| `cpu-first/`, `cpu-environment-abort/`, `cpu-final/` | Oluşmuş kanonik betik, fiş, log ve kaynak manifestleri |
| [review/implementation-files.json](review/implementation-files.json) | 9 üretim + 19 test dosyasının boyut, SHA-256 ve Git blob kimlikleri |
| [review/assembled-evidence-checks.json](review/assembled-evidence-checks.json) | Betiklerin kanonikliği, üç giriş haritasının eşitliği, 68 ham çift ve 28 blob doğrulaması |
| [run_cpu_stage.py](run_cpu_stage.py) | Dış kanonik CPU koşucusunun kullanılan kopyası |
| [manifest.json](manifest.json), [SHA256SUMS](SHA256SUMS) | Kanıt dosyalarının kimlikleri |

## Üç CPU yürütmesinin ayrımı

İlk tam koşu 52/53 geçti. 11. grup, E2 kaynakları henüz commit edilmediği için çalışma dosyasını HEAD'e bağlayan mevcut export denetiminde durdu; o export sözleşmesinde 0 vaka çalıştı. Denetim ve kanonik komut değiştirilmedi. Kök ajan aynı 28 dosyayı geçici aday commit'e sabitledi.

İkinci batch bu adayda 43 fiş ürettikten sonra kesildi. Aynı sırada başka bir ajan x86 araç zincirini çıkarıyordu; kayıtlarda `cc1plus: Killed` ve mevcut derleme süresi sınırının aşılması görüldü. Kök ajan xwin çıkarımının da SIGKILL aldığını bildirdi. Kesin ortam nedeni belirlenmedi. Bu kesilen kayıt kabul sonucu değildir; eski fiş ve loglar değiştirilmeden korunmuştur. 11. grup bu koşuda geçti.

Son tekrar aynı adayda iki işçiyle, başka çıkarım/derleme olmadan yapıldı. 36, 41 ve 46 grupları sırayla tek başına çalıştırıldı. 53/53 geçti; Killed/timeout sonuçları tekrarlanmadı. Üç koşunun giriş dosya haritaları aynı; son koşunun önce/sonra tam manifestleri bayt bayt aynıdır. Test süre sınırları ve assertion'lar değiştirilmedi.

Tarihsel E1 runner'ı kaynakta değiştirilmedi. Dış kopyadaki tek içerik farkı exclusive grubuna 46'nın eklenmesidir: `{36, 41}` → `{36, 41, 46}`. İlk ve kesilen koşuda `--workers 4`, son koşuda `--workers 2` kullanıldı. Bireysel 53 betik workflow'dan aynen çıkarıldı.

Son komut:

```sh
python /tmp/lemmylevni-115-new/e2-run-cpu-stage.py --repo /workspace/lemmylevni-src --out /tmp/lemmylevni-115-new/e2-cpu-3 --stage E2-environment-retry --workers 2
```

## Kapsam sınırları

Windows uygulaması, gerçek GPU, sağlayıcı SDK çalışması ve oyun oturumu doğrulanmadı. Kanonik yazılımsal Vulkan vakaları CPU ortamında çalıştı. `LOG_WARN` fixture sınırında bastırıldığı için gerçek `OptiScaler.log` satırı çalışma zamanında doğrulanmış sayılmaz; metin ve çağrı konumu kaynak sözleşmesinde denetlendi.

Bağımsız incelemenin kaydettiği C3 sınırı da korunur: eski davranış vakaları `estimate.source=Ffx` girdisini ayrıca denemez. Yeni etkili FFX etiketi E2 kaynak sözleşmesinde denetlenmiştir. Bu bir kod hatası olarak raporlanmadı.

Paket yürütülebilir, PE/ELF, DLL veya sağlayıcı ikilisi içermez. Ham logların içerikleri aynen korunur. `manifest.json` kendisini ve `SHA256SUMS` dosyasını kapsam dışı tutar; `SHA256SUMS`, kendisi dışında manifest dahil bütün dosyaları listeler.
