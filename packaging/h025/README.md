# H025 paketini yeniden üretme

Bu değişiklikler, `356fc90a2ec5aa3f3221c6982ae28323b65d817c` H024 kaynağı üzerine
uygulanır. Kullanıcının hedefi DLSS / Streamline FG girdisini `MFGUnlocker.asi`
üzerinden XeFG / XeMFG çıktısına bağlamaktır. Daniel 0.9 yalnız NR motorudur.

## Derleme

Ana DLL için `rebuild/build-optiscaler-cross.py`, Mochi çalışma motoru için
`rebuild/build-mochizuki-cross.py` kullanılır. İki dosya da bu kaynak sürümünden
yeniden derlenmelidir; H025 Fast Pass durumu Mochi bilgi yapısının sona eklenmiş,
boyut denetimli alanlarını kullanır.

Çapraz derleme araçları LLVM 20, MSVC başlıkları/kitaplıkları, Windows SDK,
PowerShell ve glslang gerektirir. Araç paketleri kaynak arşivine dahil değildir.
`--tools-root`, `windows-cross/` ve `pwsh-7.4.6/` alt dizinlerini içeren araç
köküdür. Vulkan başlık ve import kitaplığı bu kaynakta bulunur. Araçların gerçek
sürüm ve SHA-256 bilgileri derleme kaydına yazılır.

Ana DLL için temiz derleme ve doğrulama:

```sh
python3 packaging/h024/rebuild-tools/run-clean-build.py \
  --repo "$PWD" \
  --builder "$PWD/packaging/h025/rebuild/build-optiscaler-cross.py" \
  --tools-root "$LEMMY_TOOLS" \
  --baseline-dll "$LEMMY_H024_DLL" \
  --baseline-sha256 dc5267f3832d06d1ed56cca36c15b4001d684f2a95f4c0a9c81d96234fb31f94 \
  --out "$LEMMY_BUILD/host" --evidence "$LEMMY_BUILD/host-evidence" \
  --jobs 6 --expected-units 274

python3 packaging/h025/rebuild/build-mochizuki-cross.py \
  --repo "$PWD" --tools-root "$LEMMY_TOOLS" --glslang "$LEMMY_GLSLANG" \
  --vulkan-include "$PWD/external/vulkan/include" \
  --vulkan-lib "$PWD/OptiScaler/library/vulkan/vulkan-1.lib" \
  --out "$LEMMY_BUILD/runtime" --jobs 3 --clean
```

`h024` adlı doğrulama araçları geriye uyumlu dosya adlarını korur. Karşılaştırılan
temel sürüm, komutta verilen DLL ve kayıttaki SHA-256 değeridir. Eski rapor
alanlarındaki `h023` / `h024` etiketleri sürüm kimliği yerine kullanılmamalıdır.

## Tam paket

Temel, doğrulanmış tam H024 dağıtımıdır; boş klasörden paket üretilemez. Yeni ana
DLL'i `opennr/OptiScaler.dll` ve `daniel09/OptiScaler.dll` konumlarına, yeni Mochi
DLL'ini `opennr/MochizukiNrRuntime.dll` konumuna yerleştirin. H025 doğrulama
raporunu ekledikten sonra sonlandırıcıyı çalıştırın:

```sh
python3 packaging/h024/finalize.py "$LEMMY_STAGE" --overlay
```

Sonlandırıcı kurucuyu, Türkçe giriş dosyalarını ve kılavuzu yerleştirir; 984
çalışma zamanı eşleştirmesini ve bütünlük listesini üretir. MFG Unlocker 1.7.0
DLL'i ve iki lisans/bildirim dosyası sabit SHA-256 değerleriyle doğrulanır.
Üçüncü taraf çalışma zamanı/gölgelendirici dosyaları değiştirilmez. Kapalı
Daniel sağlayıcısı ve NR model ağırlıkları dağıtıma eklenmez; kurucu kullanıcının
mevcut yerel dosyalarını doğrular.

## Doğrulama sınırı

CPU testleri gerçek üretim sınırlarını ve arayüz kodunu çalıştırır. Kurucu
testleri gerçek PowerShell dosya işlemlerini, işlem kesilmesini ve geri almayı
özel test dosyaları üzerinde çalıştırır. Bu testlerde kapalı sağlayıcı/model
kimlikleri yalnız test kopyasında kontrollü örneklerle temsil edilir; dağıtılan
kurucuda doğrulama atlama yolu bulunmaz.

Windows PE derlemesi, 1.355 dışa aktarma sözleşmesi ve paket SHA-256 doğrulaması,
Windows üzerinde oyunu/GPU'yu çalıştırma testi değildir. Gerçek GPU sonucuna
ilişkin iddia yalnız o ortamda alınan ölçüm ve kayıtla yapılabilir.
