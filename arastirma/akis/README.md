# İki hareket motorunun karşılaştırması ve 1440p kontrolleri

13 Aralık 2026 • Yalnız araştırma

Varsayılan hareket motoru FidelityFX Optical Flow. `LegacyFlowEngine=1` ile F5 seçiliyor. H1, `PresentExperimental.h` içindeki mevcut `usedF5` koşulundan dolayı iki motor için kendiliğinden devreye girmiyor. Bu dizindeki kod DLL'e eklenmez. Deney yeni bir kurulum üretmez.

## Yöntem

- `scenes.py` iki yeni 2560×1440 dizi üretir. İlkinde kamera tek noktadan dönüyor, duruyor ve ters yöne dönüyor. İkincisinde ileri ve yanal hareket, dönüş ve düşük kontrast var. İkisinde de sabit arayüz, ön plandaki direkler, hareketli pano ve ince şerit var. Dünya konumlarından bir önceki görüntüye geri izdüşüm yapılıyor. Görüntü dışında veya farklı bir yüzeyle örtülü olan eşleşmeler puanlanmıyor.
- [İlk sahne sürümü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/552b09bdc3cb4b09ed3552c6092118ac26187003) motor çıktıları alınmadan kaydedildi. Önceki 14 dizi de aynı düzeneğe girer. İki motora başlangıç görüntüsü altı kez daha verilir. Ürün kodunda FidelityFX ilk altı karede geçerli çıktı döndürmez. Isınma sonrası aynı geçişler puanlanır. Önceki raporun F5 koşusunda bu ek hazırlık yapılmadığı için sayılar biraz farklıdır.
- `build.py` üretimdeki FidelityFX akışını, doku ayarlarını, 8×8'den tam çözünürlüğe açan kodu ve sahne kesimi davranışını derleme sırasında kaynaktan alır. Ürünle aynı SDK revizyonları ve shader üreticisi kullanılır. F5 için mevcut motor ve güven maskesi kaynakları derlenir. Her iki yol için derinlik kapalıdır. Testte gri tonlar RGB kanallarına aynen yazılır.
- `ffx` özgün SDK yoludur. `ffx64` yalnız ayrı uyumluluk deneyidir. `reduction.py` geçici SDK kopyasındaki iki tamsayı indirgemesini 64 iş parçacığının tümünü kapsayan grup belleğiyle uygular. Özgün algoritma 64 şeritli tek bir wave veya 32 şeritli iki wave varsayıyor. Küçük gruplarda kısmi sonuçlar tüm grubu temsil edemez. Bu değişiklik yalnız laboratuvardaki geçici kopyada yapılır. İki sonuç etiketi birbirinin yerine kullanılamaz.
- `pan` kalibrasyonunda bilinen hareket (3, 2) pikseldir. Dıştaki 32 piksel çıkarılır. İç alanın %75'inden fazlasında hata en çok 1 piksel değilse o yolun kalibrasyonu geçmez. Bu alt sınır deney amaçlı seçilmiştir. Araç başarısız kalibrasyonu kazanç saymaz.
- `camera.hlsl` üzerinde Fit, o karedeki 576 vektörü 64 iş parçacıklı tek grupta işleyerek yedi adım ve bir destek sayımı yapar. Her kareye birim dönüşle başlar. Önceki kareden yalnız odak başlangıç değeri taşınır. Select ikinci bir dağıtımda çalışır. F5 veya FidelityFX vektörü geçerliyse onu aynen korur. Görüntü dışındaki vektörde, önceki deneydeki `sparse_rescue` eşikleriyle 5×5 kamera eşleşmesini sınar. Üç renk kanalı eşit olduğu için araştırma shader'ı kırmızı kanalı kullanır. Gerçek renkli görüntü için bu haliyle genellenemez.
- `GpuCamera.h` içinde süreç yalnız GPU kaynaklarıyla ilerler. Önceki SDR görüntü kopyalanır, model ve seçilmiş hareket ayrı kaynaklarda tutulur. Başlangıç ve kesimde geçmiş sıfırlanır. CPU doğrulaması için `dispatch.cpp` tüm işlem kaydedildikten sonra ham ve seçilmiş vektörleri dışarı alır. Bu test kopyaları ve WARP beklemeleri oyun gecikmesi veya GPU maliyeti ölçmez. Ürün tarafına yeni bir CPU beklemesi eklenmedi.
- `score.py` içindeki `raw` motorun kendi sonucudur. `rescue` sabit CPU kenar kuralı, `gpu` shader'ın ürettiği sonuç, `border` önceki daha geniş CPU hibriti, `camera` yalnız kamera tahmini, `n3` tam derinliksiz N3'tür. Model bulunamazsa kamera adayı için ana hareket alanı korunur. Kamera ön plan için tek başına güvenli kabul edilmez.
- Hata piksel cinsinden vektör farkının uzunluğudur. Büyük hata 4 pikselden büyük fark, sıçrama ise aynı görünür yüzeyde iki ardışık hata vektörünün 1 pikselden fazla değişmesidir. `outside` tahminin önceki görüntü dışına işaret ettiği puanlanabilir konumları sayar. `outer` bunların ekranın en veya boy olarak dış %10'unda kalan kısmıdır. `unscored` doğrulanabilir önceki yüzeyi olmayan yerde yapılan değişikliklerdir. XeFG'nin ürettiği ara görüntüler ölçülmez.

## Çalıştırma

Windows'ta x64 MSVC ve SDK ile proje kökünden çalışır. İki FidelityFX alt modülü de ürünün seçtiği revizyonda olmalı. Python 3.12, NumPy 2.3.5. Yalnız komut satırından `--gpu` verildiğinde ikinci hareket dokusu etkinleşir.

```sh
python -B -I arastirma/akis/test_study.py
python -B -I arastirma/akis/run.py data --gpu --group-64
```

`--group-64` yalnız özgün kalibrasyon başarısızsa ayrı kontrolü etkinleştirir. `--ffx-only` F5'i tekrar çalıştırmadan FidelityFX'i sınar. Windows verilerini Linux'ta puanlamak için iki motora ait NPZ dosyaları aynı dizine alınır. Kaydedilen dizi kimliği üretilen 8 bit görüntülerin SHA-256 değeriyle karşılaştırılır. Puanlayıcı her sahneyi yeniden oluşturur. Aşağıdaki örnek uyumluluk kontrolü için geçerlidir. Doğrudan SDK kaydı varsa `ffx64` yerine `ffx` seçilir.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
g++ -std=c++17 -O3 -fPIC -shared arastirma/n3-hareket/f5_camera_fit.cpp -o fit.so
python3 -B -I arastirma/akis/score.py data ./fit.so results --engines f5 ffx64
```

Her NPZ dosyası motorun tam FP16 vektör alanını, kesim bayraklarını, model sayılarını ve yalnız değişen elemanların düzleştirilmiş konumlarıyla yeni değerlerini saklar. `index` sırası kare, satır ve sütundur. Başlangıç kareleri puan dışıdır. Gerçek derinlik ve hareket yalnız puanlama tarafında oluşturulur.

## 13 Aralık ölçümü

Yazılımsal D3D12 çalıştırıcısı WARP, her iki Windows sürümünde dört şerit bildirdi. Bilinen kaymada özgün SDK her yerde sıfır döndürdü. Bu nedenle aşağıdaki tabloda yalnızca F5 ve ayrı işaretlenen uyumluluk kontrolü var. Aynı girişlerden 16 dizi, 171 geçiş ve motor başına 87.003.818 görünür eşleşme ölçüldü. Aşağıdaki değerler ortalama vektör hatasını piksel olarak gösteriyor.

| Dizi | F5 | F5 + GPU kenar kuralı | ffx64 | ffx64 + GPU kenar kuralı | Derinliksiz N3 |
|---|---:|---:|---:|---:|---:|
| 720p dönüş | 4,075 | 1,664 | 1,481 | 1,473 | 0,432 |
| 1440p dönüş | 3,925 | 2,158 | 3,632 | 3,602 | 45,607 |
| 1440p yürüyüş ve dönüş | 1,767 | 1,767 | 1,110 | 1,110 | 4,339 |

- 1440p dönüşte F5 için doğrulanabilen noktaların %0,96’sı dışarıya işaret ediyor ve toplam hatanın %60,84’ünü oluşturuyor. ffx64 için aynı oranlar %0,05 ve %1,49. İki motorda da duruşun ardından ilk ters dönüşte kural değişiklik yapmadı.
- Yalnız kenar kuralı, 1440p dönüşte F5 için 220.198 büyük hatayı giderdi. Yeni büyük hata üretmedi. Diğer dizilere bakıldığında düz yüzeyde iki yeni büyük hata, tüm dizilerde toplam 75 yeni sıçrama var. F5’te 75, ffx64’te 40 değişikliğin önceki karede doğrulanabilir karşılığı yok. Bu sayımlar ayrı tutuldu.
- Daha geniş CPU seçimi 1440p dönüşte F5 ile 1,739 piksele indi. Hareketli nesnelerdeki büyük hata oranı %4,165’ten %4,177’ye çıktı. Yalnız kenar kuralında bu bölgenin ölçümleri sabit kaldı. İnce şerit ve HUD sorunları açık.
- [F5 çalıştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49093659151) Windows 2022 üzerinde 16 F5 dizisini üretti. Özgün SDK kontrolü başarısız olduğu için iş akışının tamamı başarısızdır. Windows 2025 üzerinde F5 erişim ihlaliyle durdu. [Ayrı uyumluluk çalıştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49094006286) iki ortamda da başarılı. İş akışının son hali yalnız bu ikinci kontrolü çalıştırır. İki motoru birlikte ölçmek için yukarıdaki komutu Windows 2022 ortamında kullanın.
- F5 ve ffx64 ölçümlerinin ana tablosu Windows 2022 çıktılarından gelir. Windows 2025 ile ffx64 ham vektörleri ve değiştirilen konumlar aynı. Değişen vektörlerin 43 bileşeninde en fazla 0,015625 piksel fark var. WARP sonuçlarıyla fiziksel GPU süresi, görünür iz veya gecikme hakkında karar verilemez.

NPZ ile JSON dosyalarının birlikte doğrulanması için aynı ana dizinden şu komut çalıştırılır.

```sh
python3 -B -I arastirma/akis/check_results.py data results --engines f5 ffx64
```
