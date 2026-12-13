# F5 kararlılığı ve ilk ters dönüş

13 Aralık 2026 · Araştırma · Ürün ve varsayılan motor değişmedi.

## Windows deneyi

Özgün F5 ve geçiş başına ayrı ayrı bekleyen test kopyası [aynı hata noktasını](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49097167539) gösterdi. Windows Server 2025 WARP, ilk geçerli harekette Smooth aşamasında durdu. İşlem yazma, istisna 0xc0000005 ve modül d3d10warp.dll. İkinci aşamada [döngü biçimlerini](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49097427081) ve [grup boyutlarını](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49097678364) değiştirmek bunu gidermedi. Eşitleme öncesi tekdüze erken çıkış kodunu ayırmak belirleyici oldu.

[Son deney](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49098080351) aynı sıfır yarıçapı dalını grup eşitlemesinin sonrasına taşıyor. Testin Windows 2022 tarafında sekiz koşuda 42.372.096 FP16 bileşen ve çıktı özetleri aynı. Windows 2025 tarafında özgün sürüm sekizinde de durdu, kontrol sekizini tamamladı. İki işletim sistemi arasında çıktı SHA-256 değerleri farklı. Yarıçap sıfırken ek yükleme gerçekleşiyor. Tetikleyici daraltıldı. WARP içindeki kesin neden, Radeon etkisi ve zaman maliyeti açık.

MSVC x64 ve Windows SDK komut ortamında proje kökünden çalıştırılır. İlk komut özgün akış başarısızsa hata kodu döndürür. İkincisi iki sürümü birlikte çalıştırıp sonuçları yazar. Derleme geçici dizindedir. Üretim sırasında kullandığımız gömülü shader ve imzaları değişmez.

```sh
python -B -I arastirma/akis/f5_probe.py
python -B -I arastirma/akis/smooth_probe.py --after
```

## Ölçek kontrolü

Aynı 2560×1440 karelerde yalnız arama sınırlarını ya da çalışma boyutunu değiştirir. Girişler aynı kalır. N3'ün bir önceki kareye dayalı tahmini etkin, örnekleme tohumu 1, odak serbest. 2 ve 3 numaralı tohumlarla tekrarlamak için --seed kullanılır. Yarı boyutta kamera tam piksel merkezlerine geri yansıtılır, yerel blok vektörlerinin iki bileşeni de ikiyle çarpılır. Kaba arama aralığı değiştirilirken kırpmanın etkisi --crop 24 kontrolüyle ayrılır.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -I arastirma/akis/n3_scale.py turn1440 base.json
python3 -B -I arastirma/akis/n3_scale.py turn1440 crop.json --crop 24
python3 -B -I arastirma/akis/n3_scale.py turn1440 limit.json --limit 320
python3 -B -I arastirma/akis/n3_scale.py turn1440 radius.json --radius 24
python3 -B -I arastirma/akis/n3_scale.py turn1440 both.json --radius 24 --limit 320
python3 -B -I arastirma/akis/n3_scale.py turn1440 half.json --scale 2
python3 -B -I arastirma/akis/n3_scale.py pass1440 halfpass.json --scale 2
```

| Yöntem | Dönüş ortalaması | İlk ters dönüş |
|---|---:|---:|
| Eski ±96 / ±160 | 45,607 | 193,567 |
| Yalnız blok ±320 | 45,607 | 193,567 |
| Yalnız genel ±192 | 13,970 | 78,075 |
| İki sınır birlikte | 3,353 | 27,020 |
| 1280×720 çalışma boyutu | 0,497 | 0,725 |

Sonuçlar tam çözünürlükte pikseldir. 720p üzerinde tam derinliksiz N3'ün tek başına HUD ortalaması 28,29 piksel. Bu nedenle kamera modeli ek aday olarak da sınanır.

## Yedek kamera

- `raw` kaydedilen ham hareket alanı, `edge` önceki GPU kenar kuralıdır. Bu iki sonuç 16 dizinin tümünde önceki kayda göre doğrulandı.
- Kesim yok ve GPU desteği %55'in altındaysa mevcut kare çiftinden 720p'ye kadar küçültülmüş bir görüntüde kaba kayma aranır. Bu kayma tek başına perspektif dönüşünü vermez. Bir adet kayma ile başlatılan çok ölçekli blok araması ve derinliksiz kamera çözümü kullanılır. Yedek çözüm geçmişten veri almaz. CPU üzerindeki çevrimdışı deneme maliyet tahmini değildir.
- `fallback` bu adayın desteği en az %55 ise yalnız dışarı işaret eden vektörleri sınar. `inside` zayıf karelerde önceki CPU seçicisinin görüntü içi kabul kuralını da uygular. Güçlü karelerde ikisi de `edge` sonucunu korur.
- `guarded` ilk sonuçlar görüldükten sonra eklendi. Desteği zayıf karede 32×18 örneklerden yarıdan fazlası yatay veya düşey yönde en az bir örnek aralığı kadar hareket gösteriyorsa yedek arama adaydır. Güçlü karelerde de zayıf karelerde de yalnız 5×5 çevrenin tamamı değişiklik öneriyorsa merkezdeki yeni vektör seçilir. Kod diğer deneyleri de hesapladığı için atlanabilecek aramaların sayısı bir benzetimdir.
- `cross1440` ilk 16 dizideki kararlar dondurulduktan sonra üretilen yeni kamera yoludur. Aynı sahne üreticisi kullanılır. Farklı odak, yüzey uzaklıkları, nesne yolu, ters yönde dönüş, son üç geçişte öteleme vardır. İlk ters dönüş dördüncü geçiştir.

İlk 16 dizi için eski arşivdeki data klasörü, yeni yol için son arşivdeki crossfields klasörü kullanılır. Python 3.12 ve NumPy 2.3.5.

```sh
python3 -B -I arastirma/akis/test_fallback.py
python3 -B -I arastirma/akis/fallback.py data results
python3 -B -I arastirma/akis/cross.py crossfields --score results
```

Yeni ham verileri baştan üretmek için Windows 2022'de araştırmanın derleme ortamında `python -B -I arastirma/akis/cross.py crossfields --capture` çalıştırılır. Özgün FidelityFX önceki bilinen kayma testini geçmediği için yalnız uyumluluk kontrolü FFX64 ile doğrudan F5 karşılaştırılır. Bunlar XeFG'nin oluşturduğu ara kareleri ölçmez.

## Sonuçlar

| 1440p ölçümü | F5 ham → korumalı | FFX64 ham → korumalı |
|---|---:|---:|
| İlk dönüş dizisi | 3,925 → 1,931 | 3,632 → 1,601 |
| İlk dönüşte duruş sonrası 6. geçiş | 11,248 → 4,805 | 9,793 → 2,127 |
| Yeni yolun tamamı | 3,376 → 1,826 | 3,379 → 1,449 |
| Yeni yolda duruş sonrası 4. geçiş | 9,736 → 3,403 | 8,705 → 2,104 |

Yeni yolda geniş seçim (inside) 4 pikselin üzerinde 54 yeni F5, 117 yeni FFX64 hatası üretti. Korumalı seçim (guarded) bunu sıfıra indirdi. Bu dizide 28 ve 634 yeni sıçrama var. Yedek aday desteği düştüğünde son üç geçiş boyunca sistem temel motoru korudu. Yeni yolun 8 geçişi dahil 17 dizinin 179 geçişinde motor başına 114.463.134 görünür karşılık puanlandı. F5 için 273, FFX64 için 915 değişikliğin önceki karede doğrulanabilir karşılığı yok.

Düz yüzeyde yeni kural hiçbir vektörü değiştirmedi. İlk dizilerde yedek seçim öncesi tarama olmadan F5'te 99 ve FFX64'te 102 arama isteniyordu. 32×18 ön koşulu ile bunlar 33 ve 40. Dar seçim bazen kazancı düşürüyor. Örneğin eski 720p dönüşte F5 kenar kuralı 1,664, korumalı yol 2,437 piksel. Her yöntemi her sahnede kazanmış saymamak gerekir.
