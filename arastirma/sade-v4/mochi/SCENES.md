# S0 ve S1 için doğrulanan altı dizi

[scenes.py](scenes.py) arşivdeki ilk üçer diziyi aynı sırayla üretir. Her iki kümede de **witcher3, satranc, kar** için hem RGB hem hareket vektörlerinin SHA-256 değeri [karma.json](reference/sinav/karma.json) ile birebir eşleşti. Altı dizide toplam 60 kare ve 12 doğrulanmış dizi özeti var. Bu sahnelerde hareket, ön plan ve kamera yapaydır. Burada oyun kaydı veya model sonucu ölçülmedi.

## Kimlik ve kapsam

`a6137128610d755a4e1cf4bc10827eaf0eaf1ce1` kaydının `arastirma/claude-ogrenilmis-gecis/sinav` dizinindeki [üretici](reference/sinav/diziler.py), [kaynak listesi](reference/sinav/kaynaklar.json) ve beklenen özetler, betikte sabitlenen üç SHA-256 ile denetlenir. Ardından dört girişin SHA-256 değeri kaynak listesiyle karşılaştırılır.

| Dosya | Kaynak |
|---|---|
| `witcher3_1920x1080.png` | [Mochizuki DLSSNR-AMD](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/blob/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack/input/witcher3_1920x1080.png) |
| `sssr-sample.jpg` | [GPUOpen FidelityFX SDK](https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/c6efa6bf7f2027b3ec94f28578bb5965eabb9e55/docs/techniques/media/stochastic-screen-space-reflections/sssr-sample.jpg) |
| `talos.png` | [Yerel kopya](../../../images/talos.png) |
| `christmas.png` | [Yerel kopya](../../../images/christmas.png) |

Dördüncü resim, `kar` için olası nesne dokusudur. Özel World at War kaydı eksik olduğu için üretici `alien` için yedek doku uyarısı verir ve `waw_renk` dizisini atlar. Bu iki ad iki kümede de çıktıdan çıkarılır. Yedek yolun bu iki tohumda kaydedilen `alien` baytlarıyla eşleşmesi, eksik kaynağın doğrulandığı anlamına gelmez.

## Yeniden üretim

Bu dizinde, dört özgün resmi içeren depo dışı bir `source` dizini ve boş bir `output` dizini kullanın. İlk denemede NumPy 2.2.6 ve OpenCV 4.12.0 ile altı hareket özeti eşleşti, altı RGB özeti farklıydı. Arşivin sürümleriyle iki alan da uyuştu. Sürümlerin tek tek etkisi bu deneyde ayrıştırılmadı.

```bash
D=/path/to/private/scenes
python3.12 -m venv "$D/.venv"
P="$D/.venv/bin/python"
"$P" -m pip install numpy==2.5.3 opencv-python-headless==5.0.0.93
"$P" -B -m unittest -v test_scenes.py
"$P" -B scenes.py "$D/source" "$D/output"
"$P" -B scenes.py "$D/source" "$D/output" --verify
```

Son komut kaynağı, başvuruları ve sonuçları yeniden okur. Üretici çalıştırılmaz. Her `S0.npz` ve `S1.npz` dosyasında `ad` sıralı dizi adlarını, `x` RGB8 biçiminde (3, 10, 384, 640, 3) görüntüyü, `mv` küçük uçlu float16 biçiminde (3, 10, 384, 640, 2) geriye dönük hareketi içerir. İlk karede hareket sıfırdır. Bir pikselin önceki karedeki adresi şimdiki konumuna hareket vektörü eklenerek hesaplanır. Arşiv protokolü 0–9 karelerinin hepsini işler, 3–9 karelerini puanlar.

`scenes.json` dosyası dört girdi özeti, üç arşiv özeti, dışarıda bırakılan adlar ve küme başına NPZ ile piksel ve vektör özetlerini tutar. Eşlik ölçütü her sahnenin C sırasında açılmış RGB ve MV baytlarıdır. Sıkıştırma sürümü değişirse NPZ dosyasının özeti değişebilir.

| Bu üretimin dosyası | SHA-256 |
|---|---|
| `S0.npz` | `9441625da73f0e2d6ef643cfde29c386c54417d5ec93c6af2e0de130d848e157` |
| `S1.npz` | `8d786b07cd55b05ccf807dd420e2ffb80fe54ba5112e563e3dee0a4151948dd8` |
| `scenes.json` | `89ba7b784f85d19ee5c64d389c353a12b7dcad392ea117a4e5cbce878ea68d16` |
