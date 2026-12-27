# 20. seri · NumPy ve yazılımsal Vulkan hesabı

**On sabit bankadaki 41.117.568 kanal karşılaştırmasının tamamı 0,0001 kod sınırı içinde kaldı.** NumPy ve Vulkan arasında FP16’ya dönüşümde 36 kanal ayrıldı. Bunların 28’inde en az bir sonuç yuvarlama orta noktasındaydı. FP16’dan RGB8’e geçildiğinde tüm kanallar eşleşti.

| Yöntem | En büyük ham fark (kod) | FP16 farkı | Orta noktada | Onuncu bankada ham tepe |
|---|---:|---:|---:|---:|
| Elm | 0,000060797 | 5 | 4 | 0,000015199 |
| Cedar | 0,000045598 | 15 | 9 | 0,000030398 |
| Pine | 0,000060797 | 7 | 6 | 0,000015199 |
| Spruce | 0,000075996 | 9 | 9 | 0,000015199 |

[Ön kayıttaki](CROWN-PLAN.md) dört yöntemin 3,00 gücündeki grup içi piksel aritmetiğini sınadık. [Ana kayıt](evidence/parity_crown.json) her yöntem için iki fazda 10.279.392 kanal içeriyor. Önceki dokuz bankanın 9.284.064 kanalı [19. seri](evidence/parity_grove.json) ile aynı girdi özetlerini taşıyor. Kalan 995.328 kanalda FP16 farkı da yok.

[Betik](crownparity.py) üretilmiş temiz gölgelendiriciden piksel işlevini ayırır. Girişleri depolama tamponundan alan çekirdeği Vulkan 1.3 için derler ve doğrular. Aynı FP32 girdilerle [NumPy işlevini](crownmodel.py) çağırır. Ham hata 255 ile çarpılan mutlak farktır. RGB8 için önce FP16’ya dönülür, sonra FP64’te 255 ile çarpılır ve en yakın tam sayıya, eşit uzaklıkta çift olana yuvarlanır. Sonuçlar yapay piksel girişleri ve yerel yazılım sürücüsüyle sınırlıdır. Tam kare hattı, fiziksel GPU, hız ve sahne kalitesi bu deneyin kapsamı dışındadır.

## Yeni yüzey ve değişmeyen merkez

Onuncu bankada 3.072 renk üçlüsü var. İki katkı `a=P−X` ve `b=Q−P` karşıt yönde. `255 max|a−b|` için 3, 9, 24 ve 56 kod ile iki yanda 1/16 kod uzaklıktaki noktalar seçildi. Katkılar geçmiş ve güncel girişlerine verilmeden önce FP16’ya yuvarlandı. Her fazda boşluk sıfır, yeni yüzey işareti `age=g_new` ise 0, 0,5 veya 1. Geçmiş kullanılabilirliği iki durumda da denendi. Merkez değişimi bilinmiyor işareti ile 0, 0,125, 0,499, 0,5, 0,501, 2,999, 3 ve 3,001 kod değerlerini kapsıyor. Birbirinden bağımsız verilen bu koşulların sıklığı gerçek karelerden çıkarılmadı.

Tüm bankalarda X=P=Q olan 298.080 kanalda her yöntem her iki uygulamada da X’i aynen verdi. Geçmiş kapalı bankada NumPy, geçmişi güncel katkıya eşitleyen kontrolle aynı sonucu verdi. Yeni yüzey düzeltmesinin girdisi doğrudan `age`. Geçmişin kullanılabilirlik işareti bu düzeltmeyi ayrıca kapatmıyor.

## Aynı bütçedeki iki yöntem ne zaman ayrılıyor?

Elm ve Cedar için N1 bütçesi 7,46, Pine ve Spruce için 7,38. Her iki çiftte **boşluk ve yeni yüzey işareti birlikte sıfırken 1.197.792 kanalda, boşluk birken 1.137.744 kanalda** hem NumPy hem Vulkan ham sonuçları çift içinde birebir eşleşti.

Eski `gap=0` maskesi 2.575.440 kanalı kapsıyor. Aşağıdaki sayılar her uygulamanın kendi içinde iki farklı yöntemi karşılaştırıyor. Eşleşme / fark sayıları FP32 değerleri için tam eşitlik kullanıyor. Son sütun FP16 üzerinden RGB8 kodlarının ayrıldığı kanalları veriyor. İki uygulamada bu son sütun aynı.

| Çift ve banka | NumPy eşleşen / farklı | Vulkan eşleşen / farklı | RGB8 farklı |
|---|---:|---:|---:|
| Elm–Cedar, ilk dokuz | 994.509 / 585.603 | 994.509 / 585.603 | 388.420 |
| Elm–Cedar, onuncu | 339.111 / 656.217 | 339.111 / 656.217 | 490.708 |
| Elm–Cedar, toplam | 1.333.620 / 1.241.820 | 1.333.620 / 1.241.820 | 879.128 |
| Pine–Spruce, ilk dokuz | 1.012.801 / 567.311 | 1.012.799 / 567.313 | 372.410 |
| Pine–Spruce, onuncu | 339.239 / 656.089 | 339.239 / 656.089 | 485.492 |
| Pine–Spruce, toplam | 1.352.040 / 1.223.400 | 1.352.038 / 1.223.402 | 857.902 |

Eski maskede ayrılan kanalların tamamı `gap=0, age>0` alt kümesindeydi. Bu alt kümenin 1.377.648 kanalında Elm–Cedar ham eşleşme sayısı her iki uygulamada 135.828, Pine–Spruce için NumPy’de 154.248, Vulkan’da 154.246. Her iki çiftte ham tepe yaklaşık 28,000002 kod. İki yuvarlama sonrası RGB8 tepe farkları sırasıyla 28 ve 29 kod. Bunlar yüzey işaretinin sonucu değiştirebildiğini gösterir. Değişimin kaliteye etkisi ayrıca sınanmalıdır. Her banka ve fazın `surface_pairs` kaydı eski maskeyi, alt kümeyi ve `gap=1` durumunu ayrı tutar.

## Ek tanı · Net renk eğrisinin kırılmaları

Onuncu bankada denetlenen büyüklük iki katkının farkıydı. Modelin renk eğrisi ise toplam katkının büyüklüğü olan `255 max|Q−X|` ile hesaplanıyor. Bu nedenle ana ölçümden **sonra** [ayrı bir tanıda](crownknot.py) dört kırılmayı doğrudan sınadık. İlk on bankayı ve sonuçlarını koruduk. [Ek kayıt](evidence/crownknot.json) ana kaydın SHA-256 özetini içeriyor. Temiz gölgelendirici, ayrılmış çekirdek ve SPIR-V özetlerinin her biri ana ölçümle eşleşti.

Her kod düzeyi için normalize FP32 değerin kendisi ve iki bitişik temsil kullanıldı. [Test](test_crownknot.py), 255 ile çarpmadan sonra da tepenin eşiğin altında, tam üzerinde ve üstünde olduğunu denetler. Üç tepe kanalı, iki yön ve 12 örnekten elde edilen 864 üçlü, bu kez üç boşluk değeriyle (0, 0,5, 1) ve onuncu bankanın geçmiş, yüzey, merkez ve faz koşullarıyla birleştirildi.

Yöntem başına 839.808 ek kanalda en büyük hata Cedar’da 0,000030398 koddu. Sınırı aşan kanal, FP16 veya RGB8 farkı yoktu. Her çiftte `gap=age=0` için 93.312, `gap=1` için 279.936 kanal tümüyle eşleşti. Eski `gap=0` maskesindeki 279.936 kanalın Vulkan’da Elm–Cedar için 170.266’sı, Pine–Spruce için 169.950’si ham olarak ayrıldı. RGB8 fark sayıları sırasıyla 119.838 ve 119.516 oldu.

## Tekrar

Ana girdiler ve kod `d2490d8` ile sabitlendi. [Ana test](test_crownparity.py) ve [ek test](test_crownknot.py) kendi JSON kayıtlarını Vulkan çalıştırmadan da doğrulayabilir. Tam tekrar için bu çalışma alanında [yerel sürücü dizini](LAVASTUDY.md), NumPy 2.3.5, C++20, Vulkan başlıkları ve yükleyicisi, glslang 15.2.0 ve spirv-val kullanıldı. Aygıt `llvmpipe (LLVM 20.1.2, 256 bits)`. Depo kökünden şu komutlar önce ana kaydı, ardından ona bağlı ek kaydı üretir.

```bash
source /workspace/scratch/env.sh
cd arastirma/sade-v4/odak
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 TMPDIR="$L"
export NR_RDX_DIRECT_READBACK=1
taskset -c 3 python3 -B crownparity.py --phase crown
taskset -c 3 python3 -B test_crownparity.py
taskset -c 3 python3 -B crownknot.py
taskset -c 3 python3 -B test_crownknot.py
```
