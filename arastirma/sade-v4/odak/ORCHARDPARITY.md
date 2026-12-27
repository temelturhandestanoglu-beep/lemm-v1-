# 23. seri · Orchard gösterim işlevinin eşliği

[Ön kayda](ORCHARD-PLAN.md) bağlı dört aday `3caa5ab` ile, 13. banka `a827432` ile sabitlendi. [Betik](orchardparity.py) her temiz GLSL kaynağından `v4_picture` işlevini çıkarıp Vulkan 1.3 için derler ve doğrular. Aynı FP32 girdileri iki fazda ve 3,00 güçte depolama tamponuyla çekirdeğe, ayrıca [NumPy modeline](orchardmodel.py) verir. Duvar düzeltmesi sonrasındaki P ve Q değerleri hazır kabul edilir. Grup içi yolun bu testi geçmiş üretimini, duvar taşımasını ve tüm görüntü hattını kapsamaz. Bunlar için ayrı [yüzey ölçümü](ORCHARDSURFACE.md) vardır.

[İlk 12 bankanın](evidence/parity_bough.json) girdi özetlerinin her biri önceki kayda eşlendi. Aday başına önceki 12.227.280 ve ek 1.036.800 kanal, toplam **13.264.080 kanal**. Ham mutlak fark 255 ile çarpılır ve 0,0001 RGB8 kodunu aşan her kanal ayrı kaydedilir. FP16'ya dönüştürülen sonuçların farkları ve iki yarı duyarlıklı değer arasındaki tam orta noktalar ayrıca sayılır. RGB8 için bu FP16 değerler FP64'te 255 ile çarpılıp en yakın tam sayıya, eşit uzaklıkta çift sayıya yuvarlanır.

## Aynı örnekte iki işaretli kırılma

Yeni bankanın her fazında 172.800 merkez vardır. Tam FP32 girdi SHA-256 özeti `dd31db4ef7873f8533c889f56c70466606cf1b300b82199d611b44629fcd33d2`.

- A = P−X, B = Q−P ve V = A+(Q−X). R, G, B kanalları döngüsel olarak üç role atanır. İlk kanalda B sıfırken A'nın, ikinci kanalda A sıfırken V'nin −24, −6, 0, 6 ve 24 kod kırılmaları taranır. İki eksende ayrı ayrı tam kırılma ve farkı değiştiren en yakın alt ve üst FP32 giriş kullanılır. Bu sayede 25 kırılma çiftinin dokuz yan bileşimi de aynı örnekte kurulabilir. İki eksenin aynı kanalda bağımsız değişebileceği varsayılmadı.
- Faz 0 için f=A ve r=B, faz 1 için f=B ve r=A. Üçüncü kanalda f değeri t=±32/255. Boşluk b ve c=1−0,4b ile bu kanalda r = (c‖f‖²/t² + d)t seçildi. İlk iki kanalda A ve B çarpımı sıfır olduğu için gerçek sayılarda f·(r−cf)=dt². Dolayısıyla d negatifse, diğer koşullar da sağlandığında k etkinleşebilir. Cherry ve Quince ek adımı tüm f−r−d₀ vektörü yerine yalnız f doğrultusundaki düzenlileştirilmiş izdüşümüyle uygular.
- d değerleri −2, −1, ±1/8192, ±2⁻²⁴, 0 ve 0,5. Her iki fazda |d| ≥ 1/8192 iken hedef işaret NumPy FP32 hesabında korundu. −2⁻²⁴, 0 ve +2⁻²⁴ değerlerinin her birinde iki fazda da negatif, sıfır ve pozitif sonuçlar görüldü. `offset` alanı hedef d'ye göre gruplar. Gölgelendiriciden ara değer okunmadı.
- (b, n, kullanılabilirlik) üçlüleri (0, 1, 0), (0, ½, 0), (½, 1, 0), (1−1/8192, 1, 0), (1, 1, 0), (0, 0, 0), (0, 1, 1) ve (½, ½, 1). Her örneğin iki geçmişi var. İlki güncel katkıyla eş, diğeri bağımsız. Merkez değişimi için bilinmiyor, sıfır, 0,5 ve 3 kod değerleri sabit tohumla seçildi.

## Sonuç

**53.056.320 kanal karşılaştırmasında ham sınır aşımı olmadı.** FP16'ya geçişte 81 kanalda fark görüldü. Bunların 63'ünde en az bir taraf birbirine komşu iki FP16 değerinin tam ortasındaydı. Tek RGB8 farkı Quince'te bir koddu. Ek 13. bankada FP16'da ayrılan altı kanalın tamamı RGB8'de eşleşti.

| Aday | Ham tepe, kod | FP16 farkı | Orta noktada | RGB8 farkı | 13. banka ham tepe | 13. banka FP16 farkı |
|---|---:|---:|---:|---:|---:|---:|
| Olive | 0,000030398 | 17 | 17 | 0 | 0,000015199 | 0 |
| Cherry | 0,000030398 | 27 | 26 | 0 | 0,000015199 | 0 |
| Plum | 0,000030398 | 18 | 9 | 0 | 0,000030398 | 4 |
| Quince | 0,000060797 | 19 | 11 | 1 | 0,000030398 | 2 |

[Tanık](evidence/parity_orchard.json) `results.quince.edge_gap[1].first_rounded` altında. Faz 1'de sıfırdan sayılan 88626 numaralı örneğin kırmızı kanalında NumPy 0,16668701171875 ve Vulkan 0,1666869968175888 verdi. Ham fark 0,000003800 kod. NumPy değeri FP16 orta noktasında, Vulkan bunun bir FP32 adımı altında. FP16 sonrasında RGB8 sırasıyla 43 ve 42. Bu örnekte n=1, boşluk 1/1024, geçmiş geçersiz, merkez değişimi iki koddu.

## Çift denetimleri

Olive–Cherry ve Plum–Quince çiftlerinin her birinde n=0 olan 5.653.980 kanal, kullanılabilirlik işareti açık 7.858.272 kanal ve tam boşluktaki 1.735.200 kanal iki uygulamada da çift içinde ham olarak eşleşti. Bu maskeler örtüşür. Glade, Bough ve Orchard bankalarında kullanılmayan geçmiş RGB içeriğinin değiştirilmesi farklı bir sonuç üretmedi.

Sıfır boşluk maskesi 3.561.696 kanaldır. Bu maskede çiftlerin ayrıldığı tüm konumlar n > 0 ve geçmiş işareti kapalı olan 918.567 kanallık alt kümedeydi. Olive–Cherry içinde iki uygulamada da 575.532 ham kanal ve 272.544 RGB8 kanalı farklıydı. Plum–Quince içinde NumPy'de 551.134, Vulkan'da 551.141 ham kanal farklıydı. RGB8 çift farkı ikisinde de 246.357 kanal. Bunlar iki farklı adayın aynı girdiye verdiği yanıtların farklarıdır. Aynı adayın iki uygulaması arasındaki sayımlar yukarıdaki tabloda.

## Tekrar

[Kayıt testi](test_orchardparity.py) çekirdek çalıştırmadan banka ve kaynak özetlerini, maskeleri, tanıkları ve toplamları denetler. `test_orchardparity.verify(read('parity_orchard'))` aynı kaydı doğrular. Ölçüm için [Mesa 25.2.8 ve llvmpipe LLVM 20.1.2](LAVASTUDY.md), NumPy 2.3.5, Vulkan başlıkları ve yükleyicisi, C++20, glslang 15.2.0 ile spirv-val kullanıldı. Bu ölçüm fiziksel GPU veya oyun süresi sonucu vermez.

Depo kökünden çalıştırın.

```bash
source /workspace/scratch/env.sh
cd arastirma/sade-v4/odak
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1
export TMPDIR=/workspace/scratch/orchardparity
mkdir -p "$TMPDIR"
taskset -c 3 python3 -B orchardparity.py --phase orchard
taskset -c 3 python3 -B test_orchardparity.py
```
