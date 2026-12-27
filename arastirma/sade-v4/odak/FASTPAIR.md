# Plum ton hesabında tekrarı azaltma

**İki fazda 13.264.080 RGB kanalının FP32 bitleri aynı kaldı.** Sentetik merkezlerde ton hesabına giriş sayısı 7.655.488'den 6.921.600'e düştü. Bu %9,59 daha az ton hesabı demek. Tüm gölgelendiricinin performans için derlenen SPIR-V çıktısında statik matematik komutu sayısı %1,11 azaldı. İki yüzde farklı ölçüleri anlatır. Donanım hızlanması veya kare süresi ölçülmedi.

[Ön kayıt](FASTPAIR-PLAN.md) `c028205` içinde sabitlendi. [Betik](fastpair.py) yalnız [Orchard](ORCHARD-PLAN.md) Plum kaynağının geçici kopyasını değiştirir. [Özgün 13 bankanın](evidence/parity_orchard.json) özetleri sırayla doğrulandı. Yeni sınav girdisi üretilmedi. V3 ve yeni seri adayları çalıştırılmadı.

## Ne değişti?

Aynı on altı parlaklık katsayısı ve iki eğrinin altışar renk katsayısı işlem sırasıyla korundu. Birbirinin aynı iki ton gövdesi yerine en çok iki kez geçen bir döngü yazıldı. `precise` niteleyicileri korundu. X'in kanal ortalaması, ortalamadan farkı, renk yayılımı ve yalnız X'e bağlı çarpanlar döngü dışına alındı. Başlangıçtaki P bir kez kırpıldı. Duvar kuralı, onarım, hareket ve çıkış korumalarının hesabı aynı kaldı.

- **Boşluk b = 0.** Özgün Plum ikinci tonu zaten atlıyor. Yeni kopya da asıl tonu bir kez hesaplıyor.
- **0 < b < 1.** Onarılan P ve Q başlangıçtaki kırpılmış girişlerle `floatBitsToUint` düzeyinde aynıysa ilk ton yeniden kullanılıyor. Taşınmış istek yine kendi kutusuna kırpılıyor ve renk karışımı uygulanıyor. Bitler farklıysa iki ton da hesaplanıyor.
- **b = 1.** Özgün kod ilk tonu ve taşınmış tonu hesaplıyor, ardından sonuç olarak yalnız kırpılmış taşınmış isteği seçiyor. Geçici kopya ilk tonu ve bu iki tonun farkını hesaplamıyor.
- **n = g_new = 0.** Plum'da ton sayısı n'ye bağlı değil. Geçerli geçmişte n sıfırken hareket düzeltmesi etkin olabilir. Bu yolu kaldırmak çıkışı değiştirebilir.

## Hangi yol seçildi?

Ayrı gözlem kopyaları iki gövdenin sonuna yerleştirilen işaretlerle asıl ve taşınmış tonun yürütüldüğü mantıksal yolu bildirdi. İlki için 1, ikincisi için 2, ikisi için toplam 3 döndü. İkinci ve üçüncü kanallar P ile Q'nun bit eşliğini ve geçmiş düzeltmesi dalına girilip girilmediğini verdi. İki gözlem kopyasının bu son iki işareti her merkezde eşleşti. Gözlem kopyaları renk karşılaştırmasına ve maliyet sayılarına girmedi. Sürücü kullanılmayan hesapları çıkarabilir. İşaretler fiziksel işlemci komutu saymaz.

| Merkez kümesi | Merkez | Özgün ton sayısı | Paylaşılan ton sayısı | Azalma |
|---|---:|---:|---:|---:|
| b = 0 | 1.187.232 | 1.187.232 | 1.187.232 | 0 |
| Kısmi b, aynı P ve Q | 155.488 | 310.976 | 155.488 | 155.488 |
| Kısmi b, farklı P veya Q | 2.500.240 | 5.000.480 | 5.000.480 | 0 |
| b = 1 | 578.400 | 1.156.800 | 578.400 | 578.400 |
| **Toplam** | **4.421.360** | **7.655.488** | **6.921.600** | **733.888** |

n sıfır olan 1.884.660 merkezin 494.448'inde b de sıfırdı. n sıfırken 1.015.757 merkez geçmiş düzeltmesi dalına girdi. Bu sayı, düzeltmenin son RGB8 değerini değiştirdiğini tek başına göstermez. n sıfır alt kümesinde ton sayısı 3.274.872'den 2.959.668'e indi. Tümü sıfır boşluklu `crown` bankasındaki 331.776 merkezin her birinde iki sürüm de yalnız bir ton hesapladı.

## Statik maliyet

[Ölçüm kaydındaki](evidence/fastpair.json) `costs.full` alanında Plum'ın tamamı shaderc ve Vulkan 1.3 ile iki ayrı düzeyde derlendi. İki özgün SPIR-V özeti de [Orchard maliyet kaydıyla](evidence/cost-orchard.json) birebir eşleşti. Matematik sayacı önceki [denetimdeki](../koruma/shadercheck.py) FAdd, FMul, FSub, Dot, FDiv, VectorTimesScalar ve ExtInst sınıflarını toplar. Dal sayısı OpBranchConditional, döngü sayısı OpLoopMerge sayımıdır.

| Tam gölgelendirici | Matematik | Dal | Döngü | Görüntü okuma / yazma | Bariyer | Tüm komutlar |
|---|---:|---:|---:|---:|---:|---:|
| Olağan, özgün | 1.955 | 472 | 81 | 173 / 47 | 18 | 22.867 |
| Olağan, paylaşılan | 1.802 | 476 | 82 | 173 / 47 | 18 | 22.437 |
| Performans, özgün | 11.161 | 1.787 | 126 | 674 / 131 | 15 | 42.045 |
| Performans, paylaşılan | 11.037 | 1.790 | 127 | 674 / 131 | 15 | 41.852 |

Olağan derlemede yalnız `v4_picture` içindeki statik matematik sayısı 423'ten 270'e düştü. Performans derlemesi işlevleri çağrı noktalarına açtı. Döngü gövdesinin bir defa sayılması aynı merkezde iki ayrı geçişin maliyetini yansıtmaz. Kısmi boşlukta iki farklı ton gereken 2.500.240 merkez için ek bit karşılaştırması ve döngü denetimi var. Karma bir iş grubunda aynı donanım dalgasındaki bazı merkezler ikinci geçişi gerektirebilir. Bu banka dağılımı oyunlardaki yol sıklığını tahmin etmez.

Olağan derlemede arayüz özetleri, 44 küme ve bağlama çifti, iki uzmanlaştırma kimliği ve Push bloğundaki 15 üye konumu eşleşti. Performans derlemesinde ara değişken kimliklerini de içeren ham arayüz özetleri farklıydı. Kimlikleri çıkarınca 37 küme ve bağlama çiftiyle iki uzmanlaştırma kimliği eşleşti. Mevcut denetleyici bu düzeyde Push adını bulamadığı için üye konumlarını sayamadı. Bu sayımlar tek başlarına tüm ikili arayüzün eşliğini kanıtlamaz.

## Bit denetimi ve sınırlar

Özgün Plum, paylaşılan kopya ve iki işaret kopyası için `v4_picture` aynı Orchard yardımcılarıyla ayrıldı. glslang 15.2.0 ile Vulkan 1.3'e derlendi ve spirv-val ile doğrulandı. Girdi ve sonuç aynı arabellek düzeninde llvmpipe LLVM 20.1.2 ile çalıştırıldı. Özgün kaynak, ayrılmış çekirdek ve SPIR-V özeti [23. seri kaydındaki](evidence/parity_orchard.json) Plum ile eşleşti. Tanının ana karşılaştırmasında çıktı renkleri değişiklik yapılmamış iki ölçüm çekirdeğinden alındı. İşaret kopyaları yalnız yol sayımı için çalıştırıldı.

Her iki fazın birlikte 4.421.360 merkezinde 13.264.080 kanal karşılaştırıldı. İşaretli sıfırlar dâhil farklı FP32 biti taşıyan kanal sıfır. Ham tepe 0 kod, 0,0001 üstünde kanal sıfır. FP16 ve FP16 sonrası RGB8 farkı da sıfır. Kayıt, her bankada iki fazın çıktı bit dizilerini SHA-256 ile ayrı ayrı bağlar.

Bu eşlik yalnız eski sentetik bankalar, 3,00 güç ve grup içi gösterim hesabı için ölçüldü. Tam kaynaklar statik maliyet için derlendi. Tam kare hattı ve performans seçeneğiyle derlenmiş tam gölgelendirici için bit eşliği sınanmadı. Başka aygıtlarda aynı yuvarlama veya çalışma süresi beklenemez. Kullanım kararı için gerçek görüntüde kısmi boşluğun ve iş grubu içindeki dağılımının ayrıca ölçülmesi gerekir.

## Tekrar

[Kaydedilmiş sonucu denetlemek](test_fastpair.py) için Odak dizininde ilk sınama yeterli. Tam yeniden ölçüm için aynı [Mesa ve derleyici ortamı](LAVASTUDY.md) ile özgün `plum_clean.comp` gerekir. Temiz kaynağın SHA-256 özeti `11c58efa1858bd64bcb57ae13e3bfe587e8c6df22f7616f98704f81cc047b2c5`. Çalışma alanında ilk ön denetim CPU3'te düşük öncelikli, ana koşu CPU1'de olağan öncelikli çalıştırıldı.

```bash
set -euo pipefail
source /workspace/scratch/env.sh
cd arastirma/sade-v4/odak
taskset -c 1 python3 -B test_fastpair.py
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1
export TMPDIR=/workspace/scratch/fastpair
mkdir -p "$TMPDIR"
taskset -c 1 python3 -B fastpair.py /workspace/scratch/init23/plum_clean.comp
taskset -c 1 python3 -B test_fastpair.py
```
