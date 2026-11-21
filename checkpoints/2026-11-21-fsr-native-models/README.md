# Lemmylevni 2.0 kaynak kontrol noktası

Hedef commit `0682aaf702b94386e37fbe94720b37cd69c7f7ad`, Git ağacı `f644d8640f68550d35feaeda20dc6502c3995261`. Temel sürümden hedefe kadar 13 commit, 80 değişen yol ve hedefte 8.572 izlenen dosya bulunuyor.

Donan sohbetten devralınan fa558cc kaynağı üzerinde FSR durum ve kanca yaşamı düzeltmeleri tamamlandı. Boş bir sonraki tarama önceki FSR tespitini silmiyor; aynı modül yeniden tarandığında kurulu özgün çağrı adresi korunuyor; reddedilen işlem mevcut işlev adreslerini geri yüklüyor. Vulkan ve DX12 FFX tarafında başarısız kanca kurulumu başarı olarak yayımlanmıyor. Bağımsız incelemede açık bulgu kalmadı.

## Doğrulanmış sonuçlar

| Kontrol | Sonuç | Kanıtın kapsamı |
| --- | --- | --- |
| Son kaynaktaki tam CPU workflow | 13/13 adım; 463,618 saniye | Gerçek kaynak gövdeleri ve kontrollü SDK sınırları |
| Yeni FSR / FFX regresyonları | 11/11 ve 7/7 | Boş/yinelenen tarama, başarısız işlem, özgün çağrı ve rollback |
| Bağımsız inceleme | Açık bulgu yok; 4 önceki reproducer ve 2 ek rollback kontrolü geçti | CPU test ikameleri; gerçek Detours/oyun kabulü değil |
| Temiz çekirdek Windows PE çapraz derlemesi | 279 çeviri birimi; başarılı | Kaynak manifesti derleme öncesi ve sonrası aynı; Windows ürün yürütümü yok |
| Windows PowerShell 5.1 model hazırlama | 79 mevcut + 8 süreç vakası: 87/87 | 13 değişmemiş paket dosyası, kontrollü model verisi ve 15 gerçek test aracı süreci |
| Kaynağı bağımsız arşivden geri kurma | 13 özgün commit, 8.572 dosya; fsck temiz | Hedef commit'ler başlangıç deposunda yoktu; içerikler ve kipler birebir eşleşti |

Çekirdek DLL kimliği: 35.804.160 bayt, SHA-256 `01373828ba18d7796e4b5657e5a158a1ebdfafa77829239ed62278598f4edef7`. DLL bu metin kontrol noktasına dahil edilmedi. [Doğrulama kaydı](VALIDATION.json), [kanıt dizini](evidence/SHA256-MANIFEST.json) ve [özelliklerin durumu](evidence/features/FEATURE-STATUS.md) ayrıntıları içerir.

[Windows R3 koşusu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44849041373/job/136675748591), CI commit `c3a307afc6beaede4bd73bf393ea76ba2ea0f202` üzerinden çalıştı. Bu hosting kimliği üretim commit'inden ayrıdır. Test edilen paket betikleri fa558cc'den gelir; [kaynak eşleştirmesi](evidence/installer-identity/verified.json), aynı 13 dosyanın 0682aaf paketleme işlevleriyle yeniden oluşturulduğunu ve bütün baytların eşleştiğini kanıtlar. Bu, bütün yeni ürünün Windows'ta yürütüldüğü anlamına gelmez.

371 ham Windows kaydı boyut ve SHA-256 ile doğrulandı. Arşivde 370 kayıt `evidence/native/r3/raw-records.jsonl` içinde özgün UTF-8 metinleriyle, kalan büyük sonuç ise `model-results.json` olarak saklanır. R1'deki modül yolu hatası ve R2'deki eksik test politikası ayrı başarısız kanıt olarak korunur. Önceki 0192395 CPU koşusunda PATH'te pwsh bulunmaması da tarihsel kayıttır; son 13/13 sonucuna katılmaz.

## Açık kalan kabul

Daniel NeuralHub v0.10.0-pre.1 D3D12 MFG sağlayıcısı ve NGX bağlantıları kaynakta bulunuyor; bu devam çalışmasından önce de vardı. Kullanıcının değiştirilmemiş özel hostu ve modeliyle gerçek Windows 11 / RX 9070 XT üzerinde fabrika, kuyruk bağlama, doğal ilk Present, compute-ready, Evaluate ve üretilen karenin görüntülenmesi zinciri henüz doğrulanmadı. Kare süreleri, gecikme, görüntü hataları ve oyun kararlılığı açık. Native Vulkan FG ile belirtilen x64 Vulkan/OpenGL/D3D10 Daniel sunum yolları için ayrıca geliştirme gerekiyor.

ANR FG-V.B20, 21 Kasım resmi sürüm kontrolünde güncel; sabitlenmiş 30 çalışma dosyası iç pakette eşleşiyor. Mochi tabanı özel 0.0.7 ve seçilmiş 0.0.9 uyarlamalarıdır. Bu kayıt eksiksiz stock 0.0.9 veya tüm grafik yollarının kabulü değildir. Kullanıcının yayımlamama koşulu korunarak yeni ürün ZIP'i/release oluşturulmadı. Gerçek host/model verisi veya ürün ikilisi bu kayda yüklenmedi.

| Dosya | İçerik | SHA-256 |
|---|---|---|
| `Lemmylevni-2.0.0-Tam-Kaynak.zip` | Geri yüklemede kullanılan mevcut temel kaynak arşivi | `31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab` |
| `source-checkpoint.json` | Temel arşiv kimliği, ham commit nesneleri, tam Git nesne kimlikli yamalar ve yama özetleri | `c38fd593a4c60ae8a142b45348ce7eedfa47775ead95cebbcfa7fbf470504ae0` |
| `tracked-sha256.json` | Hedefteki her dosyanın yolu, SHA-256 özeti ve Git dosya kipi | `47c6d1166ff6d74d73b49121253bdbb9b2cec0c3a5477302a536731311fdfa39` |

## Geri yükleme

Python 3.11 veya üzeri ve Git bulunan Linux ortamında aşağıdaki komutu bu klasörden çalıştırın. Temel arşiv yolunu yerel kopyaya göre düzenleyin. `--work` ve `--record` için yeni yollar seçin.

```sh
python3 -B verify-restoration.py \
  --archive /path/to/Lemmylevni-2.0.0-Tam-Kaynak.zip \
  --checkpoint source-checkpoint.json \
  --sha256 c38fd593a4c60ae8a142b45348ce7eedfa47775ead95cebbcfa7fbf470504ae0 \
  --work /tmp/lemmylevni-0682aaf-replay \
  --record /tmp/lemmylevni-0682aaf-result.json
```

Doğrulayıcı temel arşivin içindeki `restore.py` ve bağımsız Git bundle ile yeni depo kurar. Kontrol noktasını uygulamadan önce tek referansın `1005060dda55b2422bcc6be60dca8e52fd9b04e8` olduğunu ve 13 sonraki commit nesnesinin depoda bulunmadığını kontrol eder. Önceki kontrol noktasıyla aynı `replay-checkpoint.py` betiği her adımın commit kimliğini ve ağacını yeniden üretir. Son aşamada `git fsck --full --strict`, çalışma ağacının temizliği ve 8.572 dosyanın içeriği ile kipleri denetlenir. Yerel doğrulama kaydı `REPLAY-RESULT.json` içindedir.

## Yeni hedef için yeniden üretme

```sh
mkdir -p /tmp/lemmylevni-yeni-kontrol-noktasi
python3 -B create-checkpoint.py --repo /path/to/repo --target HEDEF_COMMIT \
  --prior source-checkpoint.json --out /tmp/lemmylevni-yeni-kontrol-noktasi
```

`--prior` önceki adımların yeni hedefin geçmişinde aynı sırayla ve aynı içerikle yer aldığını doğrular. Kaynak kimliği Git nesnelerinden okunur. Çıktı klasöründe önceden oluşturulmuş kontrol noktası veya dosya özeti listesi bulunmamalıdır.

## Dosya düzeni

`source-checkpoint.json` ve temel arşiv tam kaynağı yeniden kurar. `source/` yalnız değişen dosyaları ve özellik raporunda atıf verilen kaynakları doğrudan incelemek için içerir; bağımsız tam build ağacı değildir. `evidence/` test komutları, ham günlükler, sonuçlar, kaynak eşleştirmeleri ve eski başarısız denemelerin ayrılmış kayıtlarını taşır. `tracked-sha256.json` tüm hedef kaynak dosyalarının kimliğini listeler.

Windows kanıtını çevrimdışı yeniden denetlemek için `python3 -B evidence/native/r3/verify-archive.py --record /tmp/lemmylevni-native-recheck.json` çalıştırılır. Bu, kaydedilmiş kanıtı tekrar değerlendirir; Windows testlerini veya gerçek modeli yeniden çalıştırmaz.
