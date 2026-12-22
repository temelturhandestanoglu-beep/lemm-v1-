# Tekrarlama ve veri sözlüğü

Komutlar araştırma klasörünün kökünden çalışır. Yazılımsal Vulkan ve CPU ölçümü. Ürün hedefi SDR 2,00. Gerçek ekran kartı performansı ölçülmedi.

## Yalnız tabloları doğrulamak için

Python 3.12 standart kitaplığı yeterli. Sayısal satırlar `veri/` altındadır. İlk komut kayıtlı tabloyu denetler. İkinci komut tabloyu yeniden üretir.

```bash
python lab/summary.py --verify
python lab/summary.py
```

- `fast.csv` yeni sekiz sahne, iki sıra, altı ekran kuralı. `dev.csv` daha önceki 10 geliştirme sahnesinde aynı hesap. Bunlar ayrı değerlendirilir.
- `zero.csv` tohum 0 ile çalışan Ekstrapolasyon ve Gerçek 2. `dual.csv` iki akışı kullanan ayrı tanı ile tekrar hesaplanan Sade satırları. Sade satırları birebir denetlenir.
- `phase=0` sıfırlamanın ardından B, A, B şeklinde gider. İlk açılma B. `phase=1` ters sıra. `phase=-1` her karede A ölçülen yöntemlerde kullanılır. Son gruptaki slot sütunları yalnız çift ve tek zaman kümelerini gösterir.
- `same` ilk açılan ve yedi kare görünür, rengi sabit nokta sayısı. `twin_towardN` eski renge doğru en az 2,3 Lab birimi değişen pay. `twin_powerN` yönsüz max(ΔE − 1, 0). `twin_areaN` yönsüz ΔE ≥ 2,3 payı. N görünür yaştır. Önce kaynak RGB 3×3 ortalanır, sonra Lab dönüşümü uygulanır. Tolerans bu deneye aittir.
- `n` tüm eşlenebilen açılma gözlemleri. `opened/control/excess` açılan, hiç kapanmamış ve ikisinin farkı, yüzde ve puan. `power/cpower/intensity` aynı sırayla şiddetlerdir. `pair_*` yaşlara ayrılmıştır. Kontrol, her karede ön plana yuvarlanmış uzaklık histogramı eşlenerek hesaplanır.
- `obj_*` ve `empty_*` tam kare ve nesnesiz hata, renk ve hareketle hizalanmış ikinci farkın dörtte biri. CSV değerleri referanslar 1009 ve 2027 ile hesaplanan hata çarpımlarının ortalaması, kod². Kareköke en son geçilir. `detail_*` ilk iki yaşın ek incelemesidir. `local_err` aynı noktalardaki hata, `edges` yatay fark hatası, `gain` kaynağa göre mutlak düzeltmedir.
- `lab/failures.csv` aynı görüntüye gelen iki dizide eşiği sonradan geçen pikselleri ayırır. `moved_branch` ana dizi değişikliğinin, `mate_branch` ikiz değişikliğinin eksene işaretli katkısıdır. `lab/stress.csv` ve `lab/gap.csv` yalnız konum belirlemeyi ölçer. Bunlardaki oranlar 0–1 aralığında, ana tablolardaki alanlar 0–100 aralığındadır.

## Yeni sahnelerde ağ hesaplarını yinelemek için

Boş çalışma kopyası kullanın. Bu klasörün içeriğini çalışma köküne kopyalayın. Aşağıdaki üç sabit kaynak aynı depodadır.

1. `eb1c321c36664c80d451883177619cf8b6f88961` içindeki `arastirma/ikinci-gecis-ogrenci/` içeriğini `run/` altına alın. Bu klasördeki `run/experiment.py` dosyasını koruyun.
2. `BASE` değişkeni `470134b9f015f512f67a7b077c7961140f268a57` kaynak kökünü göstersin. `BRANCH` değişkeni `2432a5540c1d2d748cc14f44ec1d7e2b366a549e` içindeki `arastirma/claude-ogrenilmis-gecis` klasörünün tam yolunu göstersin.
3. Çalışma köküne büyük Silver `dlssnr.bin` gerekiyor. SHA-256 değeri `2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd`. Ağ ağırlıkları, oyun görüntüleri ve ikililer depoya eklenmedi.

Ölçüm ortamı Linux x86-64, Python 3.12.16, PyTorch 2.16.0 CPU, NumPy 2.3.5, OpenCV 5.0.0.93, Pillow 13.0.0, g++ 14.2, OpenMP, Vulkan yükleyicisi, SwiftShader ve libshaderc.so.1. `VULKAN_INCLUDE` değişkenini Vulkan başlıklarının köküne, `SWIFTSHADER_ICD` değişkenini sürücü JSON dosyasının tam yoluna ayarlayın. Farklı çalıştırma ortamlarında sayısal ayrışma olabilir.

```bash
set -eu
export VK_ICD_FILENAMES="$SWIFTSHADER_ICD"
source bol/env.sh
chmod +x lab/compile_shader.py
export GLSLC="$PWD/lab/compile_shader.py"
g++ -shared -fPIC -std=c++17 -march=native -ffp-contract=off -O3 -fopenmp run/alternating/fast.cpp -o run/alternating/fast.so
bash bol/prepare.sh
python lab/holdout.py
python lab/stress.py > new-stress.csv
python lab/flow_gap.py > new-gap.csv
for shard in 0 1
do
    python lab/generate.py "$shard"
    python lab/reference0.py "$shard"
done
python lab/measure.py fast
python lab/measure.py zero
python lab/dual.py
python lab/details.py fast
python lab/details.py zero
python lab/vk/verify.py > new-vk.csv
python -c "from lab.summary import combine; [combine(m) for m in ('fast','zero','dual','detail_fast','detail_zero')]"
python lab/summary.py
```

Önbellekteki mevcut hesaplar tekrar kullanılabilir. Baştan çalıştırırken `lab/cache` ve `lab/rows` olmayan temiz bir kopya kullanın. İki iş parçası grubu ayrı işlemci çekirdeklerinde paralel de çalışabilir. Ekstrapolasyon hesabında 0 tohumlu A ölçümleri kullanılır. Kayıp hesabında kullanılan iki referanstan hiçbiri ekran tahmininde kullanılmaz. İlk üretimdeki ek `ref_twin` ve `p1` kayıtları karar için kullanılmaz.

## Eski 20–29 dizilerini de yeniden üretmek için

Ek olarak `bf86e92960e5c1a8776c0d7a237e877731fb3a4b` kaydındaki `arastirma/claude-ogrenilmis-gecis/` içeriğini `claude/` altına kopyalayın. `images/banishers.png`, `images/upsidedown.png`, scikit-image 0.26.0, SciPy 1.17.0 ve Matplotlib 3.10.8 gereklidir. Önceki rapor [ONCEKI.md](bol/ONCEKI.md) kendi ilk ölçümüne aittir. Bu klasördeki çalışmada o dizilerden ilk 10 kare ve yalnız karşılaştırmaya giren sütunlar kullanılır.

```bash
source bol/env.sh
python bol/rebuild.py
python bol/live.py 0
python bol/live.py 1
python lab/measure.py dev
python lab/failures.py
python lab/summary.py --collect
```
