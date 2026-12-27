# Gerçek Small ve Silver için kalıcı Linux derlemesi

[build.py](build.py) depodaki [trained.cpp](../real/trained.cpp) ve [wave32.comp](../real/wave32.comp) kaynaklarını aynen derler. Çıktı dizininde tek `trained` yürütülebilir dosyası, üç gömülü shader başlığı, dört ayrı RenoDX dizini ve `build.json` kalır. Derleyici Vulkan aygıtı açmaz, sürücü seçmez ve ağ çalıştırmaz.

## Hazırlık ve doğrulama

Aşağıdaki komutlar bu çalışma alanına göredir. Alt süreçler de seçilen iki çekirdekle sınırlanır.

```sh
cd /workspace/sade/arastirma/sade-v4/mochi
source /workspace/scratch/env.sh
taskset -c 0,1 python3 -B -m unittest -v test_build
taskset -c 0,1 python3 -B build.py
taskset -c 0,1 python3 -B build.py --verify
```

Derleme [trained.sh](../real/trained.sh) ile aynı C++20, `NR_INT4=1`, proje makroları ve Vulkan 1.3 hedefini kullanır. `glslangValidator` için varsayılan yol `/workspace/scratch/lavastudy/root/usr/bin/glslangValidator` olup `--glslang` ile verilebilir. SPIR-V araçlarından `spirv-val` ve `spirv-dis` gerekir. `--host-only` arşiv ve model kökleri olmadan yalnız yürütülebilir dosyayı kurar ve `host.json` üretir. Bunun denetimi için iki bayrağı birlikte kullanın.

Tam hazırlıkta şu dosyalar ayrı ve önceden mevcut olmalıdır.

| Konum | İçerik |
|---|---|
| `--assets` altında `Lemmylevni-2.1.19-Tam-Kurulum.zip` | SHA-256 özeti sabitlenmiş tam kurulum |
| `small/dlssnr-amd` ve `silver/dlssnr-amd` | Kendi standart ağırlıkları, RDNA2 çalışma dosyaları ve arşivdeki RenoDX |
| `--pairs` altında `v3`, `spar36/spar`, `keel38/keel38`, `sill39/sill` | Her dizinde `renodx_il_sade.spv` ve `renodx_il_sade_ga.spv` |

Varsayılan `--assets` dizini `/workspace/scratch/mochi40/assets`, `--pairs` dizini `/workspace/scratch`, `--out` dizini `/workspace/scratch/mochi40/build`. Betik arşivin, iki ağın ve sekiz SPIR-V dosyasının SHA-256 özetlerini kontrol eder. Her iki orijinal RenoDX dizini arşivle aynı olmalı. V3 ikilisi arşivdeki ile birebir aynı. Yeni `renodx/{v3,spar,keel38,sill}` dizinlerinin her birinde 41 ortak dosya ve iki seçilmiş shader bulunur. Kopyalar birbirinden bağımsızdır. Ağırlıklar kopyalanmaz. RDNA2 çalışma dosyalarının bütünlük kontrolü ayrı varlık hazırlama adımına aittir.

`build.json` araç sürümlerini, etkin kaynak ve başlık özetlerini, üretilmiş dosyaları, dört dizinin içeriğini ve 3,00 için sekiz örnek komutu kaydeder. `--verify` mevcut kaydı aynı ortamda yeniden hesaplayıp karşılaştırır. Farklı bir dosya bulunursa betik üzerine yazmaz. Yeni bir derleme için ayrı `--out` verin. Bu kayıt tek başına shader’ın yüklendiğini veya hangi ağırlıkların çalıştığını kanıtlamaz.

## Aygıtta sonradan yapılacak kontroller

`env.sh` varsayılan ICD yolunu ayarlar. Kullanılacak özel sürücü ortamı bundan **sonra** hazırlanmalıdır. Aşağıdaki komutları derleyici kendisi çalıştırmaz.

```sh
d=/workspace/scratch/mochi40
"$d/build/trained" --probe
```

İstenen çıktı `measured subgroup=32 subgroups=1 shuffle-mask=ffffffff` ve çıkış kodu 0. [Ölçüm](../real/wave32.comp) her şeride kendi numarasının 100 fazlasını verip karşı şeritten okur. Uygulama şerit başına beklenen sonucu, tek alt grubu ve 32 farklı şeridi doğrular. 77 destek sorunudur. Başka bir sıfır dışı kod hatadır. Başarılı sonda henüz ağ görüntüsü üretmez.

Sonda geçtikten sonra dört karelik tek örnek şu şekilde çağrılabilir. `m` değeri `small` veya `silver`, `a` değeri yukarıdaki dört dizinden biridir. Çıktı için yeni yol kullanın.

```sh
m=small
a=v3
dest=$(mktemp -d "$d/run.XXXXXXXX")
SADE_STRENGTH=3 SADE_RGBA="$dest/$m-$a.rgba" \
  "$d/build/trained" "$d/assets/$m" "$d/build/renodx/$a" "$m" 4
```

`SADE_STRENGTH=3` tam 3,00 ayarıdır. `3.00` dizgesi özgün çalıştırıcının kabul ettiği yazımlardan biri değildir. Dört kare 320 × 320 RGBA8 biçiminde 1.638.400 bayt tutar. İlk karede iki, kalanlarda birer ağ çağrısı beklenir. `TRAINED_SMOKE_PASS` doğru standart ağ, etkin Sade yuvası, kullanılan geçmiş ve boş olmayan çıktıyı gerektirir. C++ içindeki sabit `Sade V3` satırı yuva bilgisidir. V4 kimliği için kullanılan dizin, ikili dosya özetleri ve gerçek yükleme ayrıca izlenmelidir. Bu kısa hareketli şerit deneyi kalite, iz, GPU hızı veya gecikme kabulü sağlamaz.
