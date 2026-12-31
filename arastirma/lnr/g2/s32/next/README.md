**R32 · Neverball 1.6.0 · Linux x86-64 · Mesa llvmpipe / özel Xvfb · 320×180 · kesintisiz 8,616 s. Windows’ta bugün kaynak paketi denenebilir. RX 9070 XT’de doğrulanmadı.**

[Windows x64 araştırma kaynağı ve eğitilmiş model](delivery/r32-win-source.zip) · [Sonuç](R32.md) · [Devam](DEVAM.md) · [Karar](state.json) · [Kayıtlar](evidence/failures.md)

ZIP’i kısa ve boş bir özel dizine çıkarın. 64 bit Windows PowerShell 5.1’de bu dizinden ilk kurulumu başlatın.

```powershell
.\LNR.ps1 Kur
```

İlk kurulum internet ve yerel derleme gerektirir. Arşiv oyun, ekran görüntüsü veya üçüncü taraf ikilisi içermez. Kur, gerekli sabit sürümleri ayrı bir çalışma alanına hazırlar. Mevcut Lemmylevni veya kişisel oyun dizininde çalıştırmayın. **F3** açar ve kapatır. Başlangıç kapalıdır. Pencereyi kapattıktan sonra GeriAl yalnız sahipliği doğrulanan deneme kurulumunu kaldırır. Asil, ayrı karşılaştırma kopyasını açar.

```powershell
.\LNR.ps1 Kontrol
.\LNR.ps1 Dogrula -Offline
.\LNR.ps1 Oyna -Level easy -Height 1440 -Offline
.\LNR.ps1 Oyna -Level fence -Height 1080 -Offline
.\LNR.ps1 Test -Level easy -Offline
.\LNR.ps1 Olc -Offline
.\LNR.ps1 Uzun -Offline
.\LNR.ps1 GeriAl -Offline
.\LNR.ps1 Asil -Level easy -Offline
```

Arşiv SHA-256 değeri `24ffea1dbe71e607a67713d580c3ce541e0da42ae23f9814bf56b2eec5e157a5`. R32 SHA-256 değeri `17cc9d6403b074038a033d3ef31c1ec14463b03c3e38dff28eea243ed02cc063`. Windows kurulumunun çalışması bu Linux bilgisayarda sınanamadı. Çapraz derleme ve PowerShell 7 ayrıştırma kanıtı [burada](evidence/r32-windows.json). [Eylemler ve kayıtlar](win/KULLANIM.md).

## Hangi adayı denemeli?

R32 aynı anda bağımsız C++, Vulkan hesaplama ve oyun içi OpenGL denemeleri, yüksek çözünürlük, geri alma ve kaynak paketi bulunan ana tanı adayı. R39 ve daha sonra R41 de oyunda denendi. R41, aydınlanan bölgede daha iyi olmasına rağmen aynı dokuz karede tam görüntü hatasını artırdı. R32 üzerinde oynanabilirlik veya görünüm onayı yok. Ana ürüne aktarma yapılmadı.

## Çalışma biçimi

LNG3 sürüm 13, doğrusal Rec.709 RGB. Her biri 24 kanallı iki yol toplam 2.683 FP32 katsayı içerir. Biri güçlü doğrudan aydınlatma düzeltmesini, diğeri daha önceden tonlanmış görüntüdeki düzeltmeyi öğrenir. Aynı kareden 32×32 örnekte renk istatistiği çıkaran ağ karışımı belirler. Piksel başına iki ayrı 24 kanallı ağ, parlaklık ile iki renk farkını üretir. Ortak çevre örnekleri en fazla 30 piksel uzağa uzanır. Gerçek gri gölge için ayrı öğrenilen katsayılar vardır. Çıkarım yalnız o anda HUD öncesinde çizilen oyun karesini alır. Eğitim verisi, geçmiş kareler veya Silver çalıştırıcısı gerekmez. Yerel özelliklerin etkisi ağırlıklara bağlıdır. R32’de birçok sütun sıfırdır. 32×32 ızgarada öğrenilmiş özniteliklerin ortalamasını kullanan karar ve uzak ışık kaynağının konumunu anlama ayrı denetlenir.

İki uzman için yoğun üst sınır piksel başına 2 × (24×24 + 24×24 + 24×3 + 2) = 2.452 çarp-topla. Ölçerde kare başına yaklaşık 98.320 ek çarp-topla vardır. Renk dönüşümü, dokudan okumalar ve diğer aritmetik bu sayıya dahil değildir. OpenGL yolu tek RGBA8 sahne kopyası ve 1×1 RGBA32F ölçer hedefi kullanır. Bu iki doku için 1440p’de 14,06 MiB, 1080p’de 7,91 MiB kuramsal alan gerekir. Donanım tahsisi, trafik, sürücü önbelleği ve gerçek hız farklı ölçümlerdir. Windows kartında ölçülmediler.

[Kaynaklar ve roller](candidate.json) · [Ön kayıt](ON-KAYIT.md) · [Sürüm kilidi](lock.json) · [Deneyler ve aynı ağırlıktaki metrikler](evidence/survey.json) · [İki oturumlu Silver aracı](silver/README.md) · [Windows ölçüm doğrulayıcısı](audit/KULLANIM.md).
