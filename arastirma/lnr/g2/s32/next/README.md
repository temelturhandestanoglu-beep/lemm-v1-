**R42 deneme paketi, son canlı deney R52 · Neverball 1.6.0 · Linux x86-64 · Mesa llvmpipe, özel Xvfb · 320×180 · en uzun kesintisiz etkin oyun 10,149 saniye · Windows’ta bugün kaynak paketi denenebilir. RX 9070 XT’de doğrulanmadı.**

[Windows x64 özel deneme kaynağı ve eğitilmiş R42](delivery/r42-win-source.zip) · [Sonuçlar](SONUC.md) · [Devam ve yeniden üretim](DEVAM.md) · [Kabul](state.json) · [Başarısız deneyler](evidence/failures.md)

ZIP’i kısa, boş bir özel dizine çıkarın. İlk kurulumu bu dizinde 64 bit Windows PowerShell 5.1’de başlatın.

```powershell
.\LNR.ps1 Kur
```

İlk kurulum internet, disk alanı ve yerel derleme gerektirir. Gerekli sabit sürümler deneme alanına hazırlanır. Mevcut Lemmylevni veya kişisel oyun dizinini kullanmayın. Arşiv oyun, görüntü ve üçüncü taraf ikilisi içermez. Oyunu başlatın ve **F3** ile açıp kapatın. Başlangıç kapalıdır.

```powershell
.\LNR.ps1 Oyna -Level easy -Height 1440 -Offline
```

Kaldırmak için oyun penceresini kapattıktan sonra aynı dizinde çalıştırın. Yalnızca sahipliği doğrulanmış özel kurulum kaldırılır.

```powershell
.\LNR.ps1 GeriAl -Offline
```

### Diğer işlemler

Kontrol ilk kurulumdan önce kullanılabilir. Dogrula, Test, Oyna, Olc ve Uzun kurulumdan sonra çalıştırılır. Asil ayrı karşılaştırma kopyasını açar. Çevrimdışı yeniden kurulum için doğrulanmış önbellek gerekir.

```powershell
.\LNR.ps1 Kontrol
.\LNR.ps1 Dogrula -Offline
.\LNR.ps1 Oyna -Level fence -Height 1080 -Offline
.\LNR.ps1 Test -Level easy -Offline
.\LNR.ps1 Olc -Offline
.\LNR.ps1 Uzun -Offline
.\LNR.ps1 Asil -Level easy -Offline
.\LNR.ps1 Kur -Offline
```

[Kurulum ve ölçüm ayrıntıları](win/KULLANIM.md) · [Ölçüm denetimi](audit/KULLANIM.md) · [Silver oturumları](silver/README.md)

| SHA-256 | Değer |
|---|---|
| 83.416 bayt ZIP | `dbba86d6c72e24db5d82ff2eb471932f525186e04d1513c16bb680c20040434b` |
| selected.lnr | `073bdf069e338602ce8484b0ce1a785618dfbeef95a72cad7fe28f8a59ab403e` |
| package.json | `2e10b5a21d7476e8ef5618632a3ee3f3374282fa799b32b7c1618c7d495a047e` |

Linux’ta ayrı oyun, CPU ve Vulkan denetimleri çalıştı. [Windows çapraz derleme ve PowerShell 7 ayrıştırma](evidence/r42-windows.json) Windows 5.1 çalıştırması, donanım hızı veya uzun oyun kararlılığını kanıtlamaz. R42’nin oynanabilirlik onayı yok. Önceki [R32 paketi ve olumsuz sonuçları](R32.md) ayrı saklandı. İkisini aynı klasöre açmayın.

### Motor

LNG3 sürüm 14, HUD öncesinde çizilen o anki doğrusal Rec.709 RGB görüntüsünü alır. İki 24 kanallı uzman ve ışık ölçeri toplam 2.683 FP32 katsayı içerir. Uzmanlardan biri doğrudan ışık alanını, diğeri önceden tonlanmış yüzeyleri düzeltir. Her biri parlaklık ve iki bağımsız renk farkı öğrenir. Ölçer 32×32 ızgarada öğrenilmiş özelliklerin ortalamasından bu iki çıktının karışımını hesaplar. 30 piksele uzanan komşulukta renklerin ne kadar çeşitlendiğini iki farklı ölçekte denetler. Renk dağılımı ile gerçek ışık yönü ayrı deneylerle sınanır. Nötr gölge için ayrı öğrenilen katsayılar vardır. Oyun yolunda Silver, S32, geçmiş kare, hareket alanı veya eğitim verisi gerekmez.

İki yoğun uzman için piksel başına üst sınır 2 × (24×24 + 24×24 + 24×3 + 2) = 2.452 çarp-topla. Bazı sütunlar sıfırdır. Ölçer kare başına yaklaşık 98.320 çarp-topla ekler. Renk dönüşümleri, doku okumaları ve destek hesabı bu sayıya dahil değildir. İkinci ölçekte mevcut 24 örnek yeniden kullanılır. OpenGL yolunda RGBA8 sahne kopyası ve 1×1 RGBA32F ölçer hedefi 1440p’de yaklaşık 14,06 MiB, 1080p’de 7,91 MiB kuramsal alan gerektirir. Gerçek VRAM, trafik ve zamanlama ayrıca ölçülmelidir.

[Aday kimliği](candidate.json) · [Ön kayıt](ON-KAYIT.md) · [Kilit](lock.json) · [Dosya özetleri](checksums.json) · [Deney dizini](evidence/survey.json)
