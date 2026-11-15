# Lemmylevni 1.0 derleme ve paketleme

İç `h024` / `h025` / `h027` araç ve geçmiş yolları geriye uyumluluk için
korunur. Kullanıcıya görünen sürüm 1.0'dır. Bu sürüm adı, ölçülmemiş
Windows/GPU oyun sonuçları için kararlılık garantisi değildir.

1.0, `d419a8235311118f382dd743f3fbac9c750e2f67` H026 kaynağı üzerine kuruludur.
Daniel, NR motoru olarak kalır. Kare üretimi sıradan OptiScaler XeFG çıkışında,
değiştirilmemiş MFG Unlocker 1.7.0 ASI eklentisiyle yapılır.

## Ana DLL

Mevcut LLVM 20 / MSVC / Windows SDK araç paketiyle temiz x64 derleme:

```sh
python3 packaging/h024/rebuild-tools/run-clean-build.py \
  --repo "$PWD" \
  --builder "$PWD/packaging/h025/rebuild/build-optiscaler-cross.py" \
  --tools-root "$LEMMY_TOOLS" \
  --baseline-dll "$LEMMY_H026_DLL" \
  --baseline-sha256 880e9241da79631c4df3855a8264171a51426b19d18f73cca63bf6e1eb886a55 \
  --out "$LEMMY_BUILD/host" --evidence "$LEMMY_BUILD/host-evidence" \
  --jobs 6 --expected-units 274
```

Araç kökü `windows-cross/` ve `pwsh-7.4.6/` dizinlerini içerir. Araç zinciri
kaynak dağıtımına dahil değildir. Başlangıç ve bitiş kaynak özetleri, tam komut
günlüğü, 274 derleme birimi ve 1.355 dışa aktarma sözleşmesi doğrulanmalıdır.
Mochi çalışma motorunun kaynakları 1.0'da değişmedi; doğrulanmış H025 runtime
aynı SHA-256 ile korunur. Ana DLL her iki motorun dağıtım rolünde aynı dosyadır.

## Hedefli testler

```sh
python3 tests/run_daniel_fg_tests.py --out "$LEMMY_TEST/fg"
python3 tools/test-daniel-fast.py --repo "$PWD" --out "$LEMMY_TEST/fast" --skip-shaders
python3 tools/test-daniel-native-fast.py --repo "$PWD" --out "$LEMMY_TEST/native-fast"
python3 tools/test-daniel-sdr-integration.py --repo "$PWD" --out "$LEMMY_TEST/legacy"
python3 tests/test_h026_native_fast_dispatch.py --repo "$PWD" --out "$LEMMY_TEST/public-dispatch"
python3 tests/test_h026_pending_settings.py --repo "$PWD" --out "$LEMMY_TEST/pending"
python3 tests/test_h027_save_settings.py --repo "$PWD" --out "$LEMMY_TEST/save"
python3 tests/test_h027_mochi_asi.py --repo "$PWD" --out "$LEMMY_TEST/mochi-asi"
python3 tests/test_h027_native_upscale_lifecycle.py --repo "$PWD" --out "$LEMMY_TEST/native-lifecycle"
```

Fast komutu burada CPU sınırları içindir; shader araçları olmadan yeniden shader
derlemesi istemez. 1.0 Fast çekirdek/shader algoritmasını değiştirmez.

Üretim kodunu çalıştıran CPU/ImGui/COM sınır testleri, gerçek Windows GPU veya
oyun çalıştırması olarak raporlanmaz. Testlerdeki kasıtlı bozuk mutasyonlar
beklenen başarısızlıklardır; başarılı üretim senaryolarından ayrı tutulur.

## Tam dağıtım

Doğrulanmış tam H026 paketini ayrı bir 1.0 hazırlama klasörüne kopyalayın.
Yeni ana DLL'i `opennr/OptiScaler.dll` ve `daniel09/OptiScaler.dll` konumlarına
yerleştirin. 1.0 doğrulama kayıtlarını ve raporunu ekleyin:

Profil klasörü henüz yokken, sonlandırıcıdan ÖNCE kişiye özel INI'leri üretin.
Özgün girdiler değişmez; mevcut çıktı klasörünün üzerine yazılmaz. Sonlandırıcı
sonra profil yönergesini ekler ve bütün dosyaların manifestini çıkarır.

```sh
python3 packaging/h027/build-cyberpunk-profile.py \
  --opti-ini "$LEMMY_USER_OPTI_INI" --fast-ini "$LEMMY_USER_FAST_INI" \
  --output "$LEMMY_STAGE/profiles/Cyberpunk2077"
python3 packaging/h027/finalize.py "$LEMMY_STAGE"
pwsh -NoProfile -File packaging/h027/test-legacy-profile.ps1 \
  -Package "$LEMMY_STAGE" -Output "$LEMMY_TEST/legacy-profile"
pwsh -NoProfile -File packaging/h027/test-x86-install.ps1 \
  -Package "$LEMMY_STAGE" -Fixtures "$LEMMY_FIXTURES" -Output "$LEMMY_TEST/x86"
python3 packaging/h027/test-x86-payload.py \
  --package "$LEMMY_STAGE" --out "$LEMMY_TEST/x86-payload"
python3 packaging/h025/run-package-gate.py \
  --source "$PWD" --pwsh "$LEMMY_PWSH" --package "$LEMMY_STAGE" \
  --fixtures "$LEMMY_FIXTURES" --output "$LEMMY_TEST/package" \
  --evidence "$LEMMY_TEST/package-evidence"
```

Sonlandırıcı ortak kurucuyu, 1.0 Türkçe belgelerini ve bütünlük listelerini
yerleştirir. Test araçlarının `h024` / `h025` adları geriye uyumluluk içindir.
Dağıtılan kapalı sağlayıcı/model doğrulamalarında test istisnası bulunmaz.
Model ağırlıkları ve kapalı Daniel sağlayıcısı kullanıcıdan yerel olarak alınır.

## 32 bit kurulum

Birleşik kurucu x86 DX9, DXGI (DX10/11) ve OpenGL için mevcut PE32 proxy'yi
oyun köküne; PE32+ helper, ortak ana DLL, bütün çalışma zamanı dosyaları,
iki motor profili ve normal ASI'yi `OptiScaler64` altına yerleştirir.
Fiziksel oyun kökü transaction, history, mutex ve varlık güvenlik sınırı kalır.
API kesin değilse kullanıcı seçimi veya `-X86Api dx9|dxgi|opengl` gerekir.
Eski kurulum, motor geçişi, ilk yedekler ve kurtarma yeni x86 kapısında test edilir.
Mevcut pinned taşıyıcı/helper ikilileri yeniden derlenmez; PE mimarileri,
kaynak uyumu ve mevcut derleme SHA-256 kayıtları doğrulanır. Yeni 32 bit Daniel
sağlayıcısı üretilmez; model işi ayrı 64 bit yardımcı süreçtedir.

32 bit Vulkan ve yerel DX12 ön ucu yoktur. Waitable-object DXGI sunumları
native kalabilir. Daniel legacy için SDR RGBA8/BGRA8 kısıtı korunur.
Bu kurulum testleri Windows IPC, GPU modeli veya görünür piksel testi değildir.

## Uygulanan sınırlar

Legacy NR: uygun SDR son görüntü; DX9/DX11/DX12 ve mevcut Vulkan/OpenGL köprüleri.
Gerçek native PRE gözlemi, aynı cihaz/kuyruk ve kaynak kimliği zorunludur.
Çözünürlük değiştirilmez; HUD dahil görüntü işlenir. Tahmini optical-flow ve
derinlik, oyun motorunun gerçek hareket/derinlik verisiyle eşdeğer değildir.

Native Fast: public FFX D3D12 PRE, doğrusal SDR Rec.709, preExposure=1, RGBA16F,
bir gerçek geçiş. Doğrudan DLSS/XeSS, HDR ve bilinmeyen renk girdileri kabul
edilmez. Legacy Fast aynı Mochi çekirdeklerini ve parametre matematiğini kullanır;
Mochi ile aynı görüntüyü veya FPS'yi sağlayacağı iddia edilmez.

1.0, Daniel hybrid başlatmasında host XeFG/XeLL modüllerini ASI'den önce
yükler; iki SDK kilit açma yamasını da ASI'ye bırakır. Native Capture'da no-record
latency/lock hatası yeni lease yayımlamaz. Tekrar çalıştırılabilir liste için
slot, gerçek Reset ve fence tamamlanmadan yeniden kullanılmaz. Fast teşhisi ve genel kayıt düğmesi
aynı değişikliğin parçasıdır. Varsayılan OptiScaler alt klasörü hedeflenir;
harici SDK override dizininin vendor tarafından seçildiği ayrıca gözlenmelidir.

Native upscaler bağlamının yalnız oluşturulması legacy yolu engellemez.
Gerçek dış dispatch girişinde sahiplik alınır; başarısız bir dispatch de komut
kaydetmiş olabileceği için başarılı Destroy'a kadar sahip kalır. Destroy yalnız
girişte gözlenen bağlam neslini kaldırır. Son sahip kaldırıldığında ve devam eden
dispatch döndüğünde legacy yolu yeniden kullanılabilir. GPU kaynakları ve fence
ömürleri bu CPU sahiplik sayacından bağımsız olarak korunur.

Kaynak derleyicisi, mutlak POSIX yollarının RC seçenekleriyle karışmaması için
girdi dosyasından önce `--` kullanır. `/dev/shm` ve boşluk içeren çıktı yolları
gerçek LLVM kaynak derleyicisiyle doğrulanır; tam derleme ayrı kapıdır.

Yüksek çarpan seçimi gerçek SDK kapasitesi/kabulü ve sunulan kare gözlemiyle
ayrı değerlendirilir. Bu kaynak güncellemesi bir Windows GPU test sonucu değildir.
