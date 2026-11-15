# 1.5.7 kalıcı doğrulama düzeni

Test sorumluluğu geliştirme akışındadır. Kullanıcıdan her küçük değişikliği oyunda denemesi istenmez. Bir simülasyon veya yazılım aygıtı sonucu fiziksel Radeon/oyun sonucu diye kaydedilmez.

## Kaynak ve önceki paket

Her birleşik test ve derleme temiz, commit edilmiş aynı kaynak revizyonunu kaydeder. Başarısız veya başka revizyona ait rapor yeni paket için kabul edilmez. 1.5.6 tabanı: `d534b7083ad0b2836b5a7cc6d2436064376d9678`; paket SHA256: `19813a200a94887c0525bf1bde38d889e4516d68c4f9195a21e38da52eb02499`.

## Yerel üretim gövdesi testleri

Linux: Python 3, C++20 derleyicisi, ASan/UBSan ve PATH üzerinde PowerShell gerekir. Önceki gerçek paketin çıkarılmış dizinini belirtin; özel oyun PE fixture'ları yalnız kurucunun parser'ı içindir ve çalıştırılmaz.

```bash
python3 packaging/v155/run-tests.py --version 1.5.7 \
  --baseline-156 /path/to/Lemmylevni-1.5.6 \
  --interleaved-shaders /path/to/Lemmylevni-1.5.6/opennr/dlssnr-amd/shaders/renodx \
  --out /path/to/new-evidence
```

Rapor `results.json` içindedir. Beklenen başarısız negatif kontroller ayrı işaretlenir. Test başarısı görüntü kalitesi veya oyun FPS sonucu değildir.

## Windows sanal makinesi / D3D12 WARP

`.github/workflows/fg-warp-157.yml`, Windows 2022 ve kurulu Visual C++ araçlarıyla `tools/run-fg-warp157.ps1` çalıştırır. Üretim `GuideResources` shader'ı dosyadan çıkarılır, D3DCompile ile derlenir ve WARP üzerinde gerçek D3D12 kaynaklarıyla dispatch/fence/readback yapılır. İlk tamamlanmış çalışma: https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43527622614

Bu dizindeki üç `windows-warp-*.json` dosyası ham sonucu ve kaynak eşliğini saklar. 11 üretim vakası, 11 önceki shader kontrolü, bir reddedilmiş araştırma adayı: toplam 23 dispatch. Windows checkout CRLF dönüşümü eşlik kaydında açıkça doğrulanır.

## Tam paket yaşam döngüsü

```bash
python3 packaging/v157/test-release.py \
  --package /path/to/Lemmylevni-1.5.7 \
  --base /path/to/Lemmylevni-1.5.6 \
  --pwsh /path/to/pwsh \
  --out /path/to/new-package-evidence
```

x64/x86 temiz kurulum, yükseltme, tekrar kurulum ardından geri alma, kullanıcı ayar/model dosyalarını koruma, kaldırma ve değiştirilmiş/eksik core/runtime/host/SR dosyalarının yazmadan reddi sınanır. Aynı test Windows yayın kapısında da çalıştırılır. Windows oyun/ANR/XeFG SDK sentezi veya fiziksel GPU testi değildir.

## Kalan doğrulama sınırı

Gerçek ANR/XeMFG üretilmiş kare karşılaştırması, fiziksel RX 9070 XT sürücüsü, oyun içi Phantom Blade ve farklı oyunların uzun süreli çalışması bu kanıtların kapsamına girmez. Ghosting'in sıfırlanması, tüm özelliklerin tüm oyunlarda hatasızlığı ve FPS/gecikme kazancı doğrulanmış sayılmaz.
