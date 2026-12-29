# Silver Optimized Quality · ZIP’ten ağırlık hazırlama

**Ön hazırlık geçti.** Gerçek Silver Optimized çıkarımı ve görüntü kabulü açık. Linux x64, Debian 13, GCC 14.2.0, Python 3.12.14 ve OpenSSL. Girdi [özeti doğrulanan 2.1.22 tam kurulum arşivi](../paket/inputs.txt). Her koşuda yayımlanmış iki temel model okundu. ACO girdileri geçici kopyalara alındı. Ürünün `MakeWeights` ve `PrepareRdna4` işlevleriyle oluşturulan ağırlıklar test bitince silindi.

| Kaynak | Kimlikler | Gerçek ağırlık ön hazırlığı | Benzetimli geçiş |
|---|---|---|---|
| `63312fbb6eed0e4ce8f803119dc171c88f5ac9be` | [SHA-256](inputs-222.sha256) | [çıktı](preflight.txt) | [çıktı](modes.txt) |
| `4c34a0689732beea67cfa3e373c28ce93c5cc6c2` | [SHA-256](inputs-223.sha256) | [çıktı](preflight-current.txt) | [çıktı](modes-current.txt) |

İki kaynakta da Silver Optimized ağırlığının SHA-256 özeti `b9825303819d493e6ee007675ddef382f0326952570595a1b9b56084e0b3b649` ve Small Optimized özeti `d0e0a91cb3b399dbc006805b4a17ec63141d27f71922a031383c9909216d2829` ile tam eşleşmelidir. Bozuk geçici yazım, bozuk önbellek, ACO kaydı, yönlendirme, özet ve eksik shader durumlarında test güvenli geri dönüş ister. Her kaynakta 320 INI ve menü durumu, ayrı CPU testinde 400 ağ değişimi ve 800 benzetim karesi bulunur. Sabit sıra kullanıldı. İki programın da başarı kodu 0.

[Ürün kodu](../../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp) `PrepareRdna4` içinde RX 9000 ve ACO yeteneklerini denetler. Test bu iki koşulu işlev girdisi olarak benzetir. `StartBuild` seçimi 3 ve katman 0, Quality isteğidir. [Çekirdek](../../../third_party/mochizuki/windows/src/core/nr_runtime.cpp) 2515–2528 satırlarında RDNA 4, sürücü ikilileri veya hazır ağırlık eksikse standart Silver’a döner. [Yerel Vulkan](vulkan.txt) yalnız llvmpipe CPU gösterdi. `VK_KHR_pipeline_binary` yok. Fiziksel doğrulamada aynı oturumdaki `LemmyModel220 event=active` olayının `current=CC_SILVER_AARDWOLD_OPTIMIZED` alanı, `info.optimized=1`, geçerli kare kaynağı, gerçek ağ çağrısı, Sade yöntemi ve etkin gücü eşleştirilmeli. Geri dönüş, devre dışı ağ veya eski işten gelen kare kullanıcı profili sonucu sayılamaz.

[2.1.22 kayıtlarında](../../2.1.22/COD2.md) eski `decfce1` CoD2 oturumunda Sade 3,00 ve Silver Optimized için üç etkinleşme, her seferinde 34 ACO isabeti raporlandı. Sentetik derinlik kullanılmış. Erişilebilir eşli görüntü yok. [Önceki arşiv dizileri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8bb2d7434e5489f8343a2138b3d175406759a7af/evidence/2.1.22/blocks503/README.md) standart Silver 320×320 Sade 2,00 çıktılarıdır. [Denetimdeki Sade eşliği](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/0b1cff3282a45e0f8f90eabc622eccd6994e4260/evidence/2.1.22/denetim/GORUNTU.md) denetimli ağ ikamesi kullanır.

## Tekrar

İki kaynak kökünde ayrı çalıştırın. `FULL` tam 2.1.22 ZIP’idir. `vulkaninfo` sonuçları seçili sürücüye bağlıdır.

```sh
set -eu
echo "5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759 *$FULL" | sha256sum -c -
stage=$(mktemp -d)
unzip -q "$FULL" -d "$stage"
python3 -IB tests/lemmylevni2/rdna4_219.py "$stage" "$stage/dlssnr-amd"
python3 -IB tests/lemmylevni2/rdna4_modes219.py
vulkaninfo > vulkaninfo.txt
grep -E 'deviceType|deviceName|driverInfo|VK_KHR_pipeline_binary' vulkaninfo.txt
```
