# Lemmylevni 1.5.5 — Düzeltme 1

Bu paket, daha önce dağıtılan 1.5.5 kurulumu içindir. Tam kurulum değildir.

Bu düzeltmenin kapsamı:

- ANR başlangıcında eksik olan resmi NGX taşıyıcı DLL'si eklenir; Streamline'ın aynı süreçte tekrar veya iç içe başlatılması engellenir.
- BO2 gibi x86 oyunların x64 yardımcı host yolunda XeMFG ve ANR seçimi, sunum sınırında uygulanır. Geçiş yapılamadığında eski sağlayıcıya dönüş veya açık hata durumu kullanılır. Diğer yerel D3D12 yolları için yeniden başlatmadan geçiş doğrulanmış değildir.
- NR'ye sabit sentetik derinlik gerçek oyun derinliği olarak verilmez. NR-only köprü yolunda mevcut gerçek derinlik aktarılır.
- Interleaved seçimi ile gerçekten gönderilen kare ayrılır. Menü ve kayıtlarda gerçek geçiş sayısı, hareket/derinlik durumu, reset ve kare kimliği gösterilir.
- Mevcut kare sonu beklemesi ayrıca ölçülür. Model veya kalite düşürülmez; bu yamayla FPS artışı ölçülmüş değildir.

Sağlayıcı güvenle kapatılamazsa mevcut D3D11 sunumuna dönüş denenir; bu durumda FG ve D3D12 NR kapalı kalır ve başka canlı geçiş engellenir. İşletim sistemi pencereyi veya sunumu gerçekten kaybederse yeniden başlatma gerekebilir. Bu hata yolu başarılı FG üretimi olarak gösterilmez.

1. Oyunu ve OptiScalerDx9Host yardımcısını kapatın.
2. ZIP'i oyun klasörünün dışında yeni bir klasöre çıkarın.
3. `YAMAYI-UYGULA.bat` dosyasını çalıştırın ve **oyunun EXE dosyasını** seçin.
4. Geri almak için `YAMAYI-GERI-AL.bat` dosyasını çalıştırıp aynı EXE'yi seçin.
5. Elektrik kesintisi gibi yarım kalan bir işlemde `YARIM-ISLEMI-KURTAR.bat` dosyasını kullanın.

Komut satırı:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Apply-Patch.ps1 -Target 'C:\Oyun\Game.exe'
powershell -NoProfile -ExecutionPolicy Bypass -File .\Rollback-Patch.ps1 -Target 'C:\Oyun\Game.exe'
```

Yama yalnızca ana OptiScaler DLL'sini, Mochizuki NR DLL'sini ve x86 kurulumların x64 yardımcısını değiştirir; `OptiScaler/streamline/nvngx_dlss.dll` dosyasını ekler. x86 oyunlarda x64 dosyalar mevcut `OptiScaler64` yerleşimine yazılır. INI dosyaları, modeller ve XeFG sağlayıcı DLL'leri değişmez. Eski sürüm karmaları eşleşmezse veya dosyalar kısmen değiştirilmişse işlem reddedilir. Yama zaten eksiksiz kuruluysa ikinci çalıştırma değişiklik yapmaz.

`lemmylevni-h024-history` klasörünü silmeyin: geri alma ve kesinti kurtarma kayıtları orada saklanır. Geri alma, yamanın son işlem olmasını ve yamayla değişen dosyaların sonradan değiştirilmemiş olmasını gerektirir.

`evidence` derleme/test kapsamını; `source.patch` tam kaynak farkını içerir. Kurulum testlerinin başarılı olması fiziksel GPU/oyun performansının doğrulandığı anlamına gelmez.

Yerel doğrulama Linux üzerinde Windows hedefi için derleme, CPU testleri, yazılımsal Vulkan ve gerçek PowerShell dosya işlemlerini kapsar. Yeni DLL'lerin Windows'ta yüklenmesi ve RX 9070 XT üzerinde ANR/oyun çalışması bu ortamda sınanmadı. Windows test betikleri kaynakta bulunur; çalıştırılmamış bir betik başarılı test sayılmaz.

Yama sonrası alınan NR kayıtlarını bu paketteki `Olcum-Araclari/NR-TEKRAR.exe` ve `Olcum-Araclari/nr-compare-136.py` ile inceleyin. Önceki 1.5.5 paketindeki araçlar genişletilmiş kayıt biçimini okuyamaz. Bu ölçüm araçları oyun klasörüne kurulmaz; yama klasöründen kullanılır.
