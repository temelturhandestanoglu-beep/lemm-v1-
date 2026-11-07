# Tekrar üretim için Windows çapraz araç zinciri

Bu tarif Linux üzerinde Windows PE dosyaları üretir. Üretilen EXE/DLL'leri çalıştırmaz; Windows, GPU veya oyun doğrulaması değildir. Kaynak içindeki `.cmd` tarifleri ve Visual Studio projesi yerel Windows derlemesi için ayrıca korunur.

## Araçları hazırlama

`bootstrap-pinned.py --out <arac-klasoru>` LLVM/Clang 20.1.2, LLD, DXC 1.9.2609, xwin 0.10.0 ve PowerShell 7.4.6 arşivlerini `locks` altındaki URL ve SHA-256 değerleriyle indirip doğrular. Bu komut Microsoft CRT/SDK ağacını kendiliğinden hazırlamaz. Sonraki adım, aynı araç klasöründeki xwin ile sabit Microsoft manifestini açmaktır:

```sh
python3 packaging/toolchain/bootstrap-pinned.py --out /abs/lemmylevni-tools
/abs/lemmylevni-tools/windows-cross/xwin-0.10.0-x86_64-unknown-linux-musl/xwin \
  --accept-license --arch x86,x86_64 \
  --manifest /abs/lemmylevni-tools/bootstrap-evidence/vs-manifest-17.14.44.json \
  --cache-dir /abs/lemmylevni-tools/windows-cross/xwin-cache \
  --http-retry 1 --timeout 120s splat \
  --output /abs/lemmylevni-tools/windows-cross/msvc
```

Manifest SHA-256: `b300b5af6b2056b64861c3bb0329fe3356e24cd2c4b45e9d78a9a7ec123b1ed6`. Bu oturumda çözülen Microsoft paket manifestinin SHA-256 değeri `963760b01f621ed4fa40d1cf97aeb042f7bc6e04e3176c13c38abb19d265f789`; indirilen 44 CRT/SDK yükünün özeti manifestle karşılaştırıldı. Ayrı `microsoft-payload-provenance.json` kanıtı gerçek indirilen yükleri listeler.

## Yardımcı host

```sh
python3 tools/build-dx9-host-cross.py \
  --repo /abs/lemmylevni-source \
  --toolchain /abs/lemmylevni-tools \
  --out /abs/helper-build
```

İstenirse `--revision <tam-40-haneli-commit>` verilir. Git ağacında derlenecek `host.cpp` ve yerel başlıklar bu commit ile bayt düzeyinde eşleşmelidir. Git'siz teslimde `SOURCE_REVISION.txt` ile aynı sürümü taşıyan `SOURCE-SHA256.json` gerekir. Derleme ayrı kaynak kopyasıyla yapılır; önceki ve sonraki kimlikler karşılaştırılır. Kaynak veya tarif değişirse EXE teslim edilmez. Çıktı adı `OptiScalerDx9Host.exe`, mimari AMD64, rol EXE'dir. Üç x86 proxy DLL'i bu işlemde derlenmez veya değiştirilmez.

`build-result.json` tam kaynak/dosya/araç özetlerini ve çalıştırılan komutları; `compile.log` ve `link.log` uyarıları içerir. `/Brepro`, bağlayıcının zamana bağlı PE kimliğini kaldırır. Bu oturumdaki iki ayrı çıktı klasöründe aynı girdiler aynı EXE SHA-256 değerini üretti.

Paketleyiciye yeni yardımcı host yalnız `--helper-host`, `--helper-host-sha256` ve `--helper-host-revision` birlikte verilir. Kimlik, `BUILD-INFO.json`, payload, bridge component ve critical manifest arasında karşılaştırılır. Bu parametreler yoksa önceki sabit host kimliği korunur; yeni kaynakla derlendiği iddia edilmez.

## Çekirdek ve Mochizuki

Çekirdek için `packaging/h025/rebuild/build-optiscaler-cross.py`, Mochizuki için `build-mochizuki-cross.py` tarifleri kullanılır. Her ikisi de `--repo`, `--out`, `--tools-root` kabul eder. Mochizuki tarifi ayrıca `--glslang` ister. Kullanılan glslang 16.5.0 resmi yayın arşivinin SHA-256 değeri `b9b1f96acb898a62251b171f7695efcecfc206a530299054071919b06820f657` olarak doğrulandı; sürüm ve arşiv kanıtı `glslang-result.json` içinde bulunur.

Her tarifin `build-result.json`, komut listesi ve kaynak özetleri teslim edilen ilgili ikiliyle birlikte tutulmalıdır. Mochizuki tarifinin derlediği yardımcı SPIR-V shader'ları, bütün ağ/ACO/RenoDX shader yüklerinin yeniden derlendiği anlamına gelmez. Korunan hazır shader yükleri ayrıca belirtilir.
