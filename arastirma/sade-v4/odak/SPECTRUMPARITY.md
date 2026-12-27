# 16. seri · NumPy ve yazılımsal Vulkan karşılaştırması

**Dört adayda da ham sınır aşımı, FP16 ayrımı ve RGB8 ayrımı sıfır.** İki faz ve altı bankada toplam 26.912.640 kanal karşılaştırıldı. Her adayda en yüksek mutlak fark yuvarlamadan önce 0,0000151992 RGB8 kodu oldu. Kabul eşiği 0,0001 kod. Bu bulgu yalnız piksel aritmetiği için geçerlidir.

| Aday | Beş bankada tepe | Ek bankada tepe | Aşım | FP16 farkı | RGB8 farkı |
|---|---:|---:|---:|---:|---:|
| Prizm | 0,0000151992 | 0,0000151992 | 0 | 0 | 0 |
| Amber | 0,0000151992 | 0,0000151992 | 0 | 0 | 0 |
| Iris | 0,0000151992 | 0,0000151992 | 0 | 0 | 0 |
| Topaz | 0,0000151992 | 0,0000151992 | 0 | 0 | 0 |

Geçmişin kapatıldığı `disabled` bankasında iki fazın tüm çıktıları FP32 düzeyinde birebir eşleşti. Koyu hareket bankasında en yüksek fark 0,0000037998 koddu. Dört adayın temiz shader özetleri [maliyet kaydıyla](evidence/cost-spectrum.json) eşleşti. Dört hesaplama çekirdeğinin SPIR-V özetleri birbirinden farklıydı.

## Kapsam

[Sınama betiği](spectrumparity.py) her aday için oluşturulmuş tam shader içindeki `v4_picture` fonksiyonunu derler. Grup içindeki pikselleri, güç 3,00 ve iki fazı sınar. Girdiler aynı FP32 tampondan gelir. Geçmiş ve güncel ham katkı alanları FP16’dan genişletilir. NumPy çıktısı ile Vulkan hesaplama çekirdeğinin çıktısı kanal kanal karşılaştırılır. Test, grup dışı korumayı, tam görüntüyü, fiziksel ekran kartını veya oyun süresini ölçmez.

Önceki [15. seri kaydındaki](evidence/parity_gap.json) beş banka aynı sırada ve aynı SHA-256 özetleriyle kullanıldı. Dört ortak banka toplam 5.351.904 kanal, koyu hareket bankası 589.824 kanal sağlar. Bu beş bankanın aday başına toplamı 5.941.728 kanaldır. Ana karşılaştırmadaki `slots` bankası bunun 1.337.976 kanalını kapsar.

## Ek banka

Adayları çalıştırmadan önce sabitlenen `edge_gap` bankasının tohumu 1609357, SHA-256 özeti `2cc6cfee4dbf4be5476926e42b841c61fdaa18336c15c56a0a8d5f7a43504179`. Her biri 2.048 merkezli dört grup vardır.

* İlk grupta Q’nun bir kanalı tam 0 veya 255 koddur.
* İkinci grupta bir kanal 0,6 veya 254,4 kod sınırındadır. FP32 gösteriminin hemen altı ve üstü de sınanır.
* Üçüncü grupta aynı işlem 14 ve 241 kod için uygulanır.
* Son grupta bir kanal 0,125 veya 254,875 koddur. X ve P, Q’dan kanal başına en fazla iki kod uzaklıktadır.

Aynı 8.192 merkez için sekiz boşluk ağırlığı kullanılır. Sırasıyla 0, 1/1024, 1/8, 1/4, 1/2, 3/4, FP32’de 1’den küçük en yakın değer ve 1. Her ağırlık geçmiş açık ve kapalı durumlarda, iki fazda sınanır. Bunlar aritmetiği sınamak için bağımsız seçilen koşullardır. Görüntü hattında görülme sıklıklarını belirtmezler. Ek banka 786.432 kanal, altı banka birlikte aday başına 6.728.160 kanal sağlar.

## Karar ölçütü

Yuvarlamadan önceki mutlak fark 255 ile çarpılır. Önceki 0,0001 kod sınırını aşan tek kanal bile betiğin başarısız çıkmasına yol açar. FP16 değişimleri ve FP16 ardından RGB8 yuvarlaması sonucu değişen kanallar ayrıca kaydedilir. FP16 için tam orta noktaya denk gelen farklar ayrı sayılır. Bu sayımlar ham eşik aşımını geçersiz kılmaz.

[Ölçüm dosyasında](evidence/parity_spectrum.json) `summary` altında `all` önceki beş bankayı, `edge_gap` yalnız ek bankayı, `expanded` altısını birlikte gösterir. Her fazda `failed_channels` satır ve kanal indisini, `rounded_channels` ayrıca NumPy ile Vulkan RGB8 kodlarını verir. İndisler sıfırdan başlar. Ek banka içindeki `gap`, `history` ve `boundary` ayrımları aynı karşılaştırmaların üç farklı dökümüdür. Bunlar birbirine eklenmez.

## Tekrar

Kaynak sürümü `e9016dda4ef342170a84d38bcf12e4da17439bed`. NumPy 2.3.5, glslang 15.2.0 ve llvmpipe LLVM 19.1.7 kullanıldı. [Denetimler](test_spectrumparity.py) dört testte geçti. Bunlardan biri gerçek yöntemi değiştirmeden yapay tek kanal hatasını arar. Test, sayaç veya konum silinince kaydı reddeder.

Sabit parite betiğinin kaynak listesinde modelin `rgbprojection.py` bağımlılığı yer almadığı için bu dosyanın SHA-256 özeti sürümle ayrıca karşılaştırıldı. Depo kökünde şu komutlar uygulanır.

```bash
source /workspace/scratch/env.sh
cd arastirma/sade-v4/odak
echo 'f11b8e2f9873ad43be8a37d021937b4bbd49c5af12bd292e295f513daae150cc  rgbprojection.py' | sha256sum -c -
python3 -B spectrumparity.py --phase spectrum
python3 -B test_spectrumparity.py
```

Ölçüm dosyasının SHA-256 özeti `be1e729adb5274cb834bb61331c4cffc39fb350f6bad2be76939dfb118a79b88`.
