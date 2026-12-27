# Bant serisi · Toplama sırasının etkisi

Bu tanı [ilk sınamanın](BANDPARITY.md) ardından tasarlandı. Sabit katsayılar, model, özgün gölgelendiriciler ve [ilk ret kaydı](evidence/parity_band.json) korunuyor. **Ellipse için kabul kararı değişmedi.**

## Deney

[Deney betiği](bandorder.py) her adayın grup içi Vulkan FP32 çekirdeğini üç ayrı biçimde derler. Özgün biçim 44 katkıyı sırayla toplar. Çiftli biçim her sinyalin ağırlıklı RGB ve ağırlıklı ortalama katkılarını birleştirip 22 toplamı sırayla biriktirir. Dengeli biçim aynı 22 toplamı sıra korunarak ikiye bölünen bir ağaçta toplar. Yalnız geçici GLSL dosyalarında toplamın yazımı değişir. SPIR-V çıktıları ayrı ayrı doğrulanır. Bu düzenler kaynak kodu tarif eder. Sürücünün makine komutları incelenmedi.

Beş bankada ikişer faz, güç 3,00 ve her aday ile düzen için 5.941.728 kanal karşılaştırması kullanılır. Bankalar, özgün çekirdek, SPIR-V ve model girdileri SHA-256 ile ilk kayda bağlanır. Özgün çalışmanın tepe hataları, ihlal konumları, FP16 ve RGB8 sayaçları tekrar doğrulanır.

İki başvuru da sabit modelin sıralı toplamını kullanır. NumPy FP32 ilk sınamanın ölçütüdür. NumPy FP64 aynı FP32 tamponlarını 64 bite genişleterek modelin tüm işlemlerini ve kayıtlı katsayıları yüksek hassasiyette değerlendirir. Katsayıların ve ara işlemlerin yuvarlanması da bu kıyasa girer. FP64 bir sayısal başvurudur. Algısal kaliteyi veya oyun içi doğruluğu ölçmez.

Tepe ve kareli ortalamanın karekökü (RMS), yuvarlanmadan önceki mutlak farkın 255 ile ölçeklenmiş kod birimindedir. İhlal sayısı 0,0001 kodu aşan kanalları gösterir. RGB8 farkı için her iki sonuç önce FP16’ya çevrilir, sonra 255 ile çarpılıp en yakın tamsayıya yuvarlanır. Yeni ve giderilen sayıları aynı banka, faz, satır ve kanalda özgün Vulkan sonucunun aynı başvuruya göre hatasıyla kıyaslanır. Bir kanal birkaç bankada yer alabilir.

## NumPy FP32 karşısında

| Aday | Düzen | Tepe | RMS | Aşım | RGB8 | Yeni RGB8 | Giderilen RGB8 |
|---|---|---:|---:|---:|---:|---:|---:|
| Sector | Özgün | 0,000060797 | 0,000002261 | 0 | 1 | 0 | 0 |
| Sector | Çiftli | 0,000060797 | 0,000002261 | 0 | 1 | 0 | 0 |
| Sector | Dengeli | 0,000096895 | 0,000003195 | 0 | 1 | 0 | 0 |
| Canal | Özgün | 0,000045598 | 0,000002214 | 0 | 0 | 0 | 0 |
| Canal | Çiftli | 0,000045598 | 0,000002214 | 0 | 0 | 0 | 0 |
| Canal | Dengeli | 0,000079796 | 0,000003189 | 0 | 0 | 0 | 0 |
| Ellipse | Özgün | 0,000121593 | 0,000002557 | 12 | 4 | 0 | 0 |
| Ellipse | Çiftli | 0,000121593 | 0,000002557 | 12 | 4 | 0 | 0 |
| Ellipse | Dengeli | 0,000136793 | 0,000004309 | 184 | 0 | 0 | 4 |
| Quartz | Özgün | 0,000075996 | 0,000002720 | 0 | 2 | 0 | 0 |
| Quartz | Çiftli | 0,000075996 | 0,000002720 | 0 | 2 | 0 | 0 |
| Quartz | Dengeli | 0,000136793 | 0,000004574 | 271 | 3 | 3 | 2 |

## NumPy FP64 karşısında

| Aday | Düzen | Tepe | RMS | Aşım | RGB8 | Yeni RGB8 | Giderilen RGB8 |
|---|---|---:|---:|---:|---:|---:|---:|
| Sector | Özgün | 0,000075707 | 0,000003009 | 0 | 23 | 0 | 0 |
| Sector | Çiftli | 0,000075707 | 0,000003009 | 0 | 23 | 0 | 0 |
| Sector | Dengeli | 0,000066092 | 0,000002730 | 0 | 23 | 0 | 0 |
| Canal | Özgün | 0,000082434 | 0,000003007 | 0 | 9 | 0 | 0 |
| Canal | Çiftli | 0,000082434 | 0,000003007 | 0 | 9 | 0 | 0 |
| Canal | Dengeli | 0,000061957 | 0,000002686 | 0 | 9 | 0 | 0 |
| Ellipse | Özgün | 0,000115005 | 0,000003896 | 27 | 8 | 0 | 0 |
| Ellipse | Çiftli | 0,000115005 | 0,000003896 | 27 | 8 | 0 | 0 |
| Ellipse | Dengeli | 0,000098680 | 0,000003402 | 0 | 4 | 0 | 4 |
| Quartz | Özgün | 0,000117676 | 0,000004030 | 8 | 13 | 0 | 0 |
| Quartz | Çiftli | 0,000117676 | 0,000004030 | 8 | 13 | 0 | 0 |
| Quartz | Dengeli | 0,000081049 | 0,000003513 | 0 | 8 | 0 | 5 |

## Özgün Vulkan karşısında

| Aday | Düzen | Tepe | RMS | Aşım | RGB8 |
|---|---|---:|---:|---:|---:|
| Sector | Çiftli | 0,000000000 | 0,000000000 | 0 | 0 |
| Sector | Dengeli | 0,000096895 | 0,000002911 | 0 | 0 |
| Canal | Çiftli | 0,000000000 | 0,000000000 | 0 | 0 |
| Canal | Dengeli | 0,000079796 | 0,000002912 | 0 | 0 |
| Ellipse | Çiftli | 0,000000000 | 0,000000000 | 0 | 0 |
| Ellipse | Dengeli | 0,000140592 | 0,000004046 | 114 | 4 |
| Quartz | Çiftli | 0,000000000 | 0,000000000 | 0 | 0 |
| Quartz | Dengeli | 0,000121593 | 0,000004261 | 86 | 5 |

## Yorum

* **Çiftli toplama** dört adayda da özgün Vulkan ile aynı sayısal çıktıyı verdi. SPIR-V özetleri farklı. İlk tanıdaki tek NumPy örneğinin kazancı bu Vulkan deneyinde görülmedi. Sonuç, yürütme sırasında toplamanın hangi aşamada yeniden sıralandığını göstermez.
* **Dengeli toplama** FP64’e göre dört adayın da tepe ve RMS hatasını düşürdü. Toplam 35 aşımın hepsi giderildi. RGB8 farkı 53’ten 44’e düştü. Dokuz fark giderildi, yeni fark oluşmadı.
* Sabit NumPy FP32 ölçütünde dengeli toplamın aşım sayısı 12’den 455’e çıktı. Ellipse’te 172, Quartz’ta 271 yeni aşım var. İlk 12 aşım sürüyor. RGB8 farkı yediden dörde düştü. Altı fark giderildi, üçü eklendi. Yuvarlama farkları tek kodla sınırlı kaldı.
* NumPy FP32 ve FP64 de kendi aralarında ayrışıyor. Ellipse’te 51 ham aşım var. Diğer üç adayda sıfır. Koyu hareket bankasında hiçbir Vulkan düzeni iki başvuruya göre de ham sınırı aşmadı. Bu bankada FP32’ye göre RGB8 farkı sıfır, FP64’e göre her düzen için toplam bir fark var.

Dengeli sırayı ileride NumPy ve Vulkan tarafında birlikte sınamak anlamlı. Bu deney yalnız shader tarafını değiştirdi. Yalnız FP64’e yaklaşmak sabit FP32 eşleşmesini sağlamıyor. Tam oyun görüntüsü, donanım ve süre değerlendirilmedi.

## Tekrar

Depo kökünden, ilk sınamayı üreten NumPy 2.3.5, glslang 15.2.0 ve llvmpipe LLVM 19.1.7 ortamıyla çalıştırıldı.

```bash
source /workspace/scratch/env.sh
python3 -B arastirma/sade-v4/odak/bandorder.py
```

[Ölçüm dosyasında](evidence/order_band.json) `results` sırasıyla aday, banka, düzen, başvuru ve faza göre ayrılır. `worst` satır, kanal, başvuru ve ölçüm değerlerini tutar. `rgb8_events` her fark için satır, kanal, başvuru kodu, özgün Vulkan kodu ve o düzenin kodunu tutar. İndisler sıfırdan başlar. `cpu32_vs_cpu64` yalnız NumPy hesapları arasındaki kıyastır. İlk ret kaydının SHA-256 özeti `98610dd5a08343ac5e4ccc97aa3f614239b3e4e0de905d1184cb1ae93123964a` olarak korundu.
