# Lemmylevni 1.5.5 — Düzeltme 1

Bu paket, daha önce dağıtılan 1.5.5 kurulumu içindir. Tam kurulum değildir.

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

Yama sonrası alınan NR kayıtlarını bu paketteki `Olcum-Araclari/NR-TEKRAR.exe` ve `Olcum-Araclari/nr-compare-136.py` ile inceleyin. Önceki 1.5.5 paketindeki araçlar genişletilmiş kayıt biçimini okuyamaz. Bu ölçüm araçları oyun klasörüne kurulmaz; yama klasöründen kullanılır.
