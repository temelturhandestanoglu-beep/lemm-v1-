# Sade 3.00 tek kodlu renk taraması

```sh
python -B rails.py --candidate candidates.py --out evidence/rails.json
```

NumPy ile 37 tarama ve 9.472 düz alan örneği üretilir. Her örnek ayrı bir ekranı temsil eder. İlk 33 taramada sırasıyla kırmızı, yeşil veya mavi 0’dan 255’e birer kod artar. İki sabit kanalın kendi ilk iki aşaması hiç değişmez. Son dört taramada üç kanal birlikte ilerler. Çıkış en yakın FP16 değerine çevrilir, ardından en yakın 8 bit koda yuvarlanır. Hesap CPU üzerinde yapılır. Girişlerin ve ara işlemlerin GPU hassasiyeti modellenmez.

İlk katkı p = kırp(x + d). Yerleşik durumda q = kırp(p + d). Desteğin tamamen kaybolduğu durumda q = kırp(p + 0,6 × (p − x)). slot=0, age=0, m=x ve n=p−x. Her örnekte iki ham katkı eşit kabul edilir. V3, yalnızca yerleşik düz alanlarda il.comp ve pair_boost.glsl denklemleriyle, confidence=1 alınarak hesaplanır. Tarama, değerlerin duyarlılığını ölçer. Hareketli oyun kaydı veya FPS ölçümü değildir.

| Bir kodluk adımda sabit kanalların en büyük değişimi | V3 | Layer | Guarded | SignedFix |
|---|---:|---:|---:|---:|
| Yerleşik ±6 | 3 | 3 | 1 | 1 |
| Yerleşik ±24 | 5 | 13 | 4 | 4 |
| Desteksiz ±16 | — | 13 | 6 | 6 |
| Koyu renkli yüzey | — | 10 | 6 | 3 |

Her iki yeni adayda 9.472 örneğin hiçbirinde q’nun içteki bir 8 bit kanalı 0 veya 255’e taşınmadı. En büyük sıçrama değerleri azaldı. Ancak yerleşik renk taramalarının 4.590 geçişinden 12’sinde V3 ve Layer sabit kalırken her iki yeni aday da diğer kanalları değiştirdi. Bu sayılar seçilen taramalara özgüdür.

- x=(r,144,144), d=(−2,24,−24) ve r=1→2 için p ve q sabit. Guarded ve SignedFix (0,205,83) → (0,201,87) üretiyor. G−B farkı 8 kod oynuyor. Kırmızı düzeltmenin büyüklüğü 0,55’ten 1,10’a çıkınca ortak ölçek 1’den 0,75/1,10’a iniyor. 0,75 kod payı diğer kanalların değişimini sınırlamıyor.
- Desteğin kaybolduğu x=(0,14,24), d=(−2,12,12) örneğinde p ve q’nun kırmızısı sıfır. SignedFix nötr katkı nedeniyle kırmızıyı 3’e çıkarıyor. İlk kanalın girişini 1’e yükseltmek çıkışı 2’ye düşürüyor. Guarded ve Layer kırmızıyı sıfırda tutuyor.
- Gri yüzeyde d=+32 ve x=222→223 için q=255 sabit. Üç V4 hesabında da 255→254 ters adımı var. V3 255’te kalıyor.

JSON içinde max_step sabit iki kanalın en büyük tek adımı, max_chroma bu iki kanal arasındaki farkın en büyük adımı, new_both V3 ve Layer sabitken görülen adımların sayısıdır. new_rail değişen kanal adedini, backsteps artan girişte geriye giden çıktı adedini verir. opposite, taranan kanalın kendi ilk katkısı ile q üzerine gelen son düzeltmenin ters işaretli olduğu örnekleri sayar. Bu tek başına algısal hata ölçütü değildir.

## Ek üç CPU deneyi

Channel, Guarded içindeki ortak çarpanı kaldırarak her bileşeni ayrı sınırlıyor. Aligned aynı düzeltmeyi oyunun ilk rengi ile iki geçişli temel arasındaki değişimin yönü ve boyuyla sınırlıyor. Shoulder ise son düzeltmenin büyüklüğünü 0 ve 1 uçlarından en yakın olanına mesafeyle sınırlıyor. Bu üç hesap sadece sayısal deneydir. Vulkan sonucu yoktur.

component.py ayrıca parlak düz alanda yalnız kırmızıyı değiştirir. İlk ve ikinci katkı, sabit G ve B seviyesi ile kırmızı girişinde 255 adım birlikte 42.075 geçiş verir. Bu ayrı bir duyarlılık ölçümüdür. Koyu renk karışımlarını içermez. Kanal bağımsızlığı yalnızca son sınırlayıcı için geçerlidir. Önceki aydınlık ve renk hesapları hâlâ kanallar arası etki yaratabilir.
