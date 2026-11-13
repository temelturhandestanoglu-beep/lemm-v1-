# H026 derleme ve paketleme

H026, `8236efe9e17b33647917e21b3ea7cbf62a0da5c4` H025 kaynağı üzerine kuruludur.
Daniel, NR motoru olarak kalır. Kare üretimi sıradan OptiScaler XeFG çıkışında,
değiştirilmemiş MFG Unlocker 1.7.0 ASI eklentisiyle yapılır.

## Ana DLL

Mevcut LLVM 20 / MSVC / Windows SDK araç paketiyle temiz x64 derleme:

```sh
python3 packaging/h024/rebuild-tools/run-clean-build.py \
  --repo "$PWD" \
  --builder "$PWD/packaging/h025/rebuild/build-optiscaler-cross.py" \
  --tools-root "$LEMMY_TOOLS" \
  --baseline-dll "$LEMMY_H025_DLL" \
  --baseline-sha256 a6fee710f3f5769768f57b318c831ce55a1c83c65649e89e217620f5bfc94b82 \
  --out "$LEMMY_BUILD/host" --evidence "$LEMMY_BUILD/host-evidence" \
  --jobs 6 --expected-units 274
```

Araç kökü `windows-cross/` ve `pwsh-7.4.6/` dizinlerini içerir. Araç zinciri
kaynak dağıtımına dahil değildir. Başlangıç ve bitiş kaynak özetleri, tam komut
günlüğü, 274 derleme birimi ve 1.355 dışa aktarma sözleşmesi doğrulanmalıdır.
Mochi çalışma motorunun kaynakları H026'da değişmedi; doğrulanmış H025 runtime
aynı SHA-256 ile korunur. Ana DLL her iki motorun dağıtım rolünde aynı dosyadır.

## Hedefli testler

```sh
python3 tests/run_daniel_fg_tests.py --out "$LEMMY_TEST/fg"
python3 tools/test-daniel-fast.py --repo "$PWD" --out "$LEMMY_TEST/fast"
python3 tools/test-daniel-native-fast.py --repo "$PWD" --out "$LEMMY_TEST/native-fast"
python3 tools/test-daniel-sdr-integration.py --repo "$PWD" --out "$LEMMY_TEST/legacy"
python3 tests/test_h026_native_fast_dispatch.py --repo "$PWD" --out "$LEMMY_TEST/public-dispatch"
python3 tests/test_h026_pending_settings.py --repo "$PWD" --out "$LEMMY_TEST/pending"
```

Üretim kodunu çalıştıran CPU/ImGui/COM sınır testleri, gerçek Windows GPU veya
oyun çalıştırması olarak raporlanmaz. Testlerdeki kasıtlı bozuk mutasyonlar
beklenen başarısızlıklardır; başarılı üretim senaryolarından ayrı tutulur.

## Tam dağıtım

Doğrulanmış tam H025 paketini ayrı bir H026 hazırlama klasörüne kopyalayın.
Yeni ana DLL'i `opennr/OptiScaler.dll` ve `daniel09/OptiScaler.dll` konumlarına
yerleştirin. H026 doğrulama kayıtlarını ve raporunu ekleyin:

```sh
python3 packaging/h026/finalize.py "$LEMMY_STAGE"
pwsh -NoProfile -File packaging/h026/test-legacy-profile.ps1 \
  -Package "$LEMMY_STAGE" -Output "$LEMMY_TEST/legacy-profile"
python3 packaging/h025/run-package-gate.py \
  --source "$PWD" --pwsh "$LEMMY_PWSH" --package "$LEMMY_STAGE" \
  --fixtures "$LEMMY_FIXTURES" --output "$LEMMY_TEST/package" \
  --evidence "$LEMMY_TEST/package-evidence"
```

Sonlandırıcı ortak kurucuyu, H026 Türkçe belgelerini ve bütünlük listelerini
yerleştirir. Test araçlarının `h024` / `h025` adları geriye uyumluluk içindir.
Dağıtılan kapalı sağlayıcı/model doğrulamalarında test istisnası bulunmaz.
Model ağırlıkları ve kapalı Daniel sağlayıcısı kullanıcıdan yerel olarak alınır.

## Uygulanan sınırlar

Legacy NR: uygun SDR son görüntü; DX9/DX11/DX12 ve mevcut Vulkan/OpenGL köprüleri.
Gerçek native PRE gözlemi, aynı cihaz/kuyruk ve kaynak kimliği zorunludur.
Çözünürlük değiştirilmez; HUD dahil görüntü işlenir. Tahmini optical-flow ve
derinlik, oyun motorunun gerçek hareket/derinlik verisiyle eşdeğer değildir.

Native Fast: public FFX D3D12 PRE, doğrusal SDR Rec.709, preExposure=1, RGBA16F,
bir gerçek geçiş. Doğrudan DLSS/XeSS, HDR ve bilinmeyen renk girdileri kabul
edilmez. Legacy Fast aynı Mochi çekirdeklerini ve parametre matematiğini kullanır;
Mochi ile aynı görüntüyü veya FPS'yi sağlayacağı iddia edilmez.

6× yalnız gerçek sağlayıcı kapasitesiyle sunulur. ASI'nin eşzamansız ilk bağlam
hazırlanma yarışı için sahte hazır durumu veya zorlanmış kapasite eklenmemiştir.
İstek, SDK kabulü ve gözlenen sunulan kare sayısı ayrı raporlanır.
