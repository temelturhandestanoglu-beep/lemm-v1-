# Gerçek Mochizuki ağları için yalıtılmış Vulkan deneyi

Sade 3,00 araştırması. Burada sürücü, giriş ve model denetimleri ayrı tutulur. [Başvuru](REFERENCE.md) · [ağırlıklar](ASSETS.md) · [araçlar](DEPS.md) · [derleme](BUILD.md) · [sahne kaynakları](SCENES.md) · [bellek](RANGE.md) · [şerit ölçümü](STRIPE.md).

## 32 şerit sorununu yeniden üretme

Ubuntu 24.04 için Mesa 25.2.8 ikilisinde (`bd9a708b927aff0b327725af4816c54c53107017e443c72de26e65c310ec67ca`) özgün denetleyici [iki alt grup ve sıfır shuffle maskesi](evidence/mesa25-control.txt) ölçtü. Özellik sorgusu yine 32 diyordu. Çıkış 77. Bu, 51977497627 numaralı eski koşuda tarif edilen hata biçimini yerelde yeniden gösteriyor.

[Başvuru yaması](reference/gercek-ag/surucu_yama.py) yalnız `dee3b2f283b53a609bd52d0b198e9077ff27127d958511ecd7eb6b8407b1feed` ikilisini kabul ediyor. [Aynı sürüm yazılı Ubuntu arşiv dosyası](https://launchpad.net/ubuntu/+archive/primary/+files/mesa-vulkan-drivers_26.0.8-1ubuntu0.3_amd64.deb) burada farklı çıktı. Paketin SHA-256 değeri `27db5fa34d50d208b58cc94317b573065329740bb98d0e12b7947b06a9d02a4e`, lavapipe kitaplığınınki `d9a8bc5d4b3ec0e065562d362541c2a4cb3f3d6208ac715f7ff1dcf01289d164`. Kitaplık LLVM 21.1 ve glibc 2.43 istiyor. İkili yama bu dosyaya uygulanmadı.

Yürütme ortamı **Debian 13 x86-64, Mesa 25.2.8 kaynak derlemesi, LLVM 20.1.2**. Sadece araştırma dizinindeki ICD seçilir. Sistem sürücüsü, ürün, V3 ve başvuru dalı değiştirilmez. [mesa32.py](mesa32.py) kaynak arşivi ve beş dosyayı sabitler. Vektör genişliğini 1024 bite, 32 bit sözcükler için hesap ve doku yollarının üst sınırını 32'ye çıkarır. Tek seviyeli texel okumasında LOD skaler, geçersiz seviye maskesi şerit başınadır. Bu derlemenin kapsamı tek seviyeli hesaplama deneyidir. Genel grafik sürücüsü olarak kullanılmaz.

1. [İlk derleme](evidence/wave40.json) özgün programla iki ölçümde de `subgroups=1 shuffle-mask=ffffffff` verdi. Model açıldığında ilk engel CPU'nun tek birleşik bellek türüydü. İstisna sırasında kalan tampon da Vulkan hatası verdi.
2. [cpu_host.py](cpu_host.py) depoya yazmadan ayrı bir geçici kaynak kopyası oluşturur. CPU ve Mesa llvmpipe sürücü kimliğini arar. DEVICE_LOCAL zorunluluğunu ve aktarım kopyalarını korur. CPU'da ayrıca HOST_VISIBLE olan türü kabul eder. İlk uyarlamada her ağ 54 doğrulama hatası verdi. İki geçersiz çalıştırma sonlandırıldı. [Reddedilen dört kayıt](evidence/rejected40.json) görüntü puanı taşımaz.
3. Nihai deney programı desteklenen `VK_EXT_pipeline_robustness` özelliğini aygıt kurulurken etkinleştirir. [compute_limits.py](compute_limits.py) özel llvmpipe kaynağında yalnız ağın gerektirdiği 307.555.232 baytlık aralığı ve 65.536 baytlık paylaşımlı belleği açar. Mesa'da `lp_state_cs.c` iş grubunun ihtiyacına göre dinamik bellek ayırır. `lvp_descriptor_set.c` ve `lp_jit.c` tampon genişliğini doğrudan aktarır. Sınır ilanına güvenilmez. [Tam adres denetimi](RANGE.md) ile şerit testi [ikinci derlemede](evidence/wave40b.json) ikişer kez geçti.
4. [CPU deney programı](evidence/cpu40.json) ile ağın üretim kodu, çağrı sayısı, geçmiş, etkin ağ kimliği, alfa ve gerçek şerit ölçümü korunur. Deney dosyasında geçen `slot=3` sahne programının yüklendiği konumdur. V4 için V3 ikilisi çağrılmaz. Teste ait iki ayrı SPIR-V özeti, model ve çıktı dosyaları birlikte ele alınır. CPU süreleri kart performansına çevrilmez.

## Tekrar

Aşağıdaki örnek temiz bir çalışma dizininde, [bağımlılıklar](DEPS.md), Vulkan SDK, [özgün test programı](BUILD.md), ağırlıklar ve shader çiftleri hazırken çalışır. `lab` ayrı, boş derleme yolları içermelidir. Derlemeyi yüklemek veya sistem ICD dosyalarını düzenlemek gerekmez.

```bash
set -eu
mo="$PWD"
lab=/workspace/scratch/mochi40
source /workspace/scratch/env.sh
source "$lab/deps/env.sh"
cd "$lab"
uv venv --python "$(command -v python3)" mpy
uv pip install --python mpy/bin/python meson==1.13.1 ninja==1.13.2 Mako==1.4.3 pyyaml==6.0.5 packaging==26.4 ply==3.11 setuptools==84.2.1
export PATH="$lab/mpy/bin:$PATH"
export CPATH="$lab/deps/root/usr/include:$lab/deps/root/usr/include/libdrm:${CPATH:-}"
export LIBRARY_PATH="$lab/deps/root/usr/lib/x86_64-linux-gnu:${LIBRARY_PATH:-}"
curl -fLO https://archive.mesa3d.org/mesa-25.2.8.tar.xz
echo "097842f3e49d996868b38688db87b006f7d4541e93ce86d2f341d8b3e7be7c93  mesa-25.2.8.tar.xz" | sha256sum -c -
tar -xf mesa-25.2.8.tar.xz
python3 -B "$mo/mesa32.py" "$lab/mesa-25.2.8" > source-pins.json
meson setup out mesa-25.2.8 --prefix="$lab/local" --wrap-mode=nofallback -Dbuildtype=plain -Doptimization=0 -Db_ndebug=true -Dplatforms=[] -Dvulkan-drivers=swrast -Dgallium-drivers=llvmpipe -Dglx=disabled -Dopengl=false -Degl=disabled -Dgles1=disabled -Dgles2=disabled -Dgbm=disabled -Dgallium-va=disabled -Dgallium-vdpau=disabled -Dllvm=enabled -Dshared-llvm=enabled -Dvideo-codecs=[] -Dbuild-tests=false
drv=out/src/gallium/targets/lavapipe/libvulkan_lvp.so
ninja -j 4 -C out "${drv#out/}"
python3 -B "$mo/wavecheck.py" "$lab"
mkdir -p "large/$(dirname "$drv")"
python3 -B "$mo/compute_limits.py" "$lab/mesa-25.2.8" source-pins.json > large/source-pins.json
mv "$drv" stage1.so
ninja -j 2 -C out "${drv#out/}"
cp "$drv" "large/$drv"
mv stage1.so "$drv"
python3 -B "$mo/cpu_host.py" "$lab/build" "$lab/large/build"
python3 -B "$mo/wavecheck.py" "$lab/large"
```

`wavecheck.py` mevcut kanıtı yeniden okuyabilir. İki yeni ölçüm için yeni ve boş deney dizini gerekir. Aynı derleme ağacında tekrar Ninja çağırmadan önce ilk ve ikinci kitaplıkların kimliğini kontrol edin. Oluşan ikinci dosyanın özetini kullanarak [aralık testini](RANGE.md) çalıştırın. Ölçüm ve sürücü özeti birlikte değerlendirilir. Eksik denetim, doğrulama hatası veya bellek hatası taşıyan çıktı başarı sayılmaz.
