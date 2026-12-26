# İzlek deneylerini tekrarlama

Dondurulmuş V3 koruması, 3.00 için geçici araştırma shader'ı ve iki vekil ağ kullanılıyor. İlk iki aşamanın karşılaştırma verileri dahil, V3 ekran çıktısı aday hesabına girmiyor. Kaynak ve referans dizinlerinin kimliği önceki Eksen çalışmasındaki gibi doğrulanır. Girdiler için [Eksen belgelerine](../eksen/HOW.md) ve [kapalı kamera yolu deneyine](RETURN.md) bak. Son deneyde beş sahnenin önce ve sonra JPEG’leri yalnız doku kaynağıdır.

## CPU

İzlek klasöründe çalış. DATA değişkeni sabit The Witcher 3 dosyalarını, TEX ise kaynak listesi ve JPEG’lerin bulunduğu klasörü gösterir. Python 3, NumPy, Pillow gerekir. Aynı ortamda doğrulanmış girişleri kullan. Büyük testler mevcut kayıtların üzerine yazar, karşılaştırma için ayrı çalışma kopyası kullan.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 solve.py "$DATA"
python3 stage.py
bash trial.sh tiles "$DATA"
for t in filament transverse oblique exposure transitions rails
do
    bash trial.sh "$t"
done
python3 unseen.py
python3 field_check.py
python3 toneprobe.py --candidate axis.py --out evidence/toneprobe.json
for t in terrain boundary phase spectrum
do
    python3 "$t.py"
done
for t in streams stream noise colour realtex
do
    bash stress.sh "$t" "$TEX"
done
for side in before after
do
    python3 return_test.py --candidate axis.py --textures "$TEX" --side "$side"
done
(cd donanim && python3 -m unittest test_crosscheck)
(cd ../timing && python3 -m unittest test_paired)
```

## Shader ve yazılımsal Vulkan

Depo kökünde, önceki shader denetimindeki derleyicilerle çalış. GPU sayacı veya gerçek ağ ölçümü alınmaz. Her testte araştırma için ayrı kaynak üretip geçici klasörde derle. 1.00 ve 2.00 çıktı kilitleri ile ağ girdisi denetimi korunur.

```bash
set -eu
lab=arastirma/sade-v4/izlek
sha256sum -c arastirma/sade-v4/v3.sha256
GEN=shader bash "$lab/static.sh" shield anchor vector common
GEN=tether bash "$lab/static.sh" tether elastic orbit sail
GEN=derive bash "$lab/static.sh" photo slopefit tempo weft
GEN=field bash "$lab/static.sh" pulse ripple bank wake
python3 -B "$lab/cost.py"
```

Vulkan koşuları için mevcut araştırma işindeki doğrulanmış SPIR-V klasörü ile iki vekil ağ gerekir. Her grubun anahtarı ve aday listesi series.py içindedir. Derleme ve çalıştırma örneği aşağıda. Bu komut ham çıktıyı verir. Depodaki evidence altındaki metinler yalnız ölçüm satırlarını içerir.

```bash
for group in trace link rate field
do
    for net in base alt
    do
        EDIT="$net" bash "$lab/run.sh" "$base" "$group"
    done
done
```

## Kayıt denetimi

İzlek klasöründe aşağıdaki komutlar sayısal kayıtları işler. İlk grup önceki Shield ve V3 ile, diğerleri dondurulmuş V3 ile birebir eşleşmek zorundadır. On altı kasıtlı bozuk günlük ayrı dizinde sınanır. Üretilen scores.json tekrar üretilebildiği için sürüm kontrolü dışındadır.

```bash
python3 -B replay.py
python3 -B verify.py
python3 -B decision.py --require-clean
```

Son komut her yöntemde en az bir gerileme varsa 1 döndürür. Bu denetimde aday kalması ürüne geçiş onayı vermez. Gerçek RX 9070 XT deneyi için ayrıca [ters sıralı tekrarların denetimi](donanim/KARSILASTIRMA.md) gerekir.
