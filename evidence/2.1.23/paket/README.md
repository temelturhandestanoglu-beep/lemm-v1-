# Dağıtılmış 2.1.22 paketinin sınanması

Bu dizin yalnız özgün 2.1.22 girdilerine aittir. 2.1.23 kurulum arşivi oluşturulmadı. Debian 13 x86-64 üzerinde Python 3.12.14 kullanıldı. Ürün kaynak kaydı `63312fbb6eed0e4ce8f803119dc171c88f5ac9be`. Test araçları, giriş özetleri ve tam çıktılar aşağıdadır.

- [Girdi denetimi](inputs.txt) 2.1.22 tam ZIP için 392.057.798 baytı ve `5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759` özetini doğruladı. 2.1.19, 2.1.22 ve 18153099441 numaralı OpenFG ve OpenSR arşivlerinin CRC sınaması geçti. 2.1.22 içinde 1.336 içerik dosyası ve SHA256SUMS.txt var. İki dağıtım modeli ve sekiz SPIR-V programı 2.1.19 ve 2.1.22 için bayt düzeyinde eşleşti. Eski INI yalnız onaylı farklarla elde edildi. [Özgün derleme koşusundaki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541181277) 501 OpenFG ve OpenSR dosyasının her biri 2.1.22 paketindeki karşılığıyla eşleşti.
- [Açılan klasör](folder.txt) hem `sade217.py --folder` hem de GNU `sha256sum --strict` ile denetlendi. Özgün iç listenin özeti ve her içerik dosyası doğrulandı.
- [Yedi olumsuz denetim](negative.txt) doğru özgün ZIP’i kabul etti. İki ters PE mimarisi, iki eksik model, bozuk özet biçimi, yanlış özet ve 391.118.848 baytta kesilmiş kopya reddedildi. Mimari ve model sınamalarında geçerli yeni özet listesi yazıldı. Özgün dosyanın özeti değişmedi. İlk altı denetim `ana` dalının `f7e4da160dd6db77a618a00b6581572adeb66b11` kaydındaki bağımsız Python kodudur. Yayın işi çalıştırılmadı.
- [RDNA 4](rdna.txt) 52/52 Small, 70/70 Silver, 88 ayrı ACO kaydı ve 232 özet doğruladı. Tek baytlık başlık ve gövde değişiklikleri ile bozuk kod sağlama toplamı reddedildi. Bu sınama Silver Optimized ağırlıklarının gerçek bir oyunda yüklendiğini göstermez.
- Ek denetim, sekiz RenoDX programını ayrı ayrı bir bit değiştirilmiş kopyalarla ve her değişiklik için doğru yeni iç özetle sınadı. Özgün `sade217.check` işlevi sekiz kopyayı da reddetti. [Ham kayıt](inputs.txt) her dosyanın adını ve özgün özetini içerir.

## Tekrar

Depo kökünde `OLD` 2.1.19 ZIP’ine, `FULL` 2.1.22 ZIP’ine, `OPEN` 18153099441 arşivine işaret eder. Hatalı veya erişilemeyen girdi başarı sayılmaz. Başarı kodu 0. Bağımsız olumsuz kontroller geçici kopyalarda veya bellekte çalışır.

```sh
python3 -IB tests/lab222/package_inputs223.py "$OLD" "$FULL" "$OPEN"
python3 -IB tests/lab222/package_negative223.py "$FULL"
stage="$(mktemp -d)"
unzip -q "$FULL" -d "$stage"
python3 -IB tests/lemmylevni2/sade217.py --folder "$stage"
(
    cd "$stage" || exit 1
    echo '244c68677e29b20adddaeda438fd06546c4296a219a3157c4e3b91fbf3ad56b1 *SHA256SUMS.txt' | sha256sum -c - &&
    sha256sum --quiet --strict -c SHA256SUMS.txt &&
    test "$(find . -type f | wc -l)" -eq 1337
)
python3 -IB tools/rdna4_219.py test "$stage/dlssnr-amd"
```

## Yerel denemede bağımsız CI girdisi

Windows derlemesinin modelsiz ZIP’ini içeren 18154209908 numaralı arşivin GitHub üst verileri 52541181277 koşusunu ve yukarıdaki kaynak kaydını gösteriyor. Beklenen dış arşiv boyutu 206.871.568 bayt ve SHA-256 özeti `ac1f73c0604b065da2f0ecb2d1abbc819d81e45e930b82cb9ef1a25db3217519`. İki GitHub eklentisi indirme denemesi zaman aşımına uğradı. Yönlendirme üzerinden indirme bağlantısı HTTP 403 ile reddedildi. Bu arşiv doğrulanamadı.

[ZIP denetimi](no-ci.txt) ve [karşılaştırma](compare-errors.txt) `LEMMY_217_CI_ZIP` eksikliği nedeniyle kod 1 ile durdu. Karşılaştırma raporunun tamamının SHA-256 özeti `45b92340e8442c27674585d4f2e431779d893a1ad885b8442acbd59fda3f0b22`. Özgün kurulum paketi kendi doğrulama girdisi olarak kullanılmadı. Bu nedenle modelsiz ZIP’ten paket kurma, bağımsız tam karşılaştırma ve `paket215_bozuk.py` kapsamındaki 62 bozuk paket sınaması açık kaldı. Yukarıdaki ayrı denetimler bu sonuçları karşılamaz.

Aynı kaynak kaydında, iki arşivin dış özetleri doğrulandıktan sonra `BUILD` ve `RUNTIMES` sırasıyla 18154209908 ve 18153099441 arşivlerinin açıldığı dizinlerdir.

```sh
export LEMMY_217_CI_ZIP="$BUILD/dist/Lemmylevni-2.1.22.zip"
export LEMMY_218_RUNTIMES="$RUNTIMES" LEMMYLEVNI_RUNTIMES=1
python3 -B tools/zip-denetim.py "$FULL" "$OLD"
python3 -B tools/lemmylevni-tam-paket.py compare "$OLD" "$FULL" 2.1.19-lemmylevni 2.1.22-lemmylevni compare.md
python3 -B tests/lemmylevni2/sade217.py "$OLD" "$LEMMY_217_CI_ZIP" "$RUNTIMES" "$FULL"
python3 -B tests/lemmylevni2/paket215_bozuk.py "$OLD" "$FULL" 2.1.19-lemmylevni 2.1.22-lemmylevni
```
