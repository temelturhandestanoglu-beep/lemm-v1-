FG-FPS-20261115 - dar duzeltme adayi

Oyunu ve oyuna bagli islemleri kapatin. Paket dosyalarini birlikte tutun.
KUR.bat dosyasini calistirin. Paket oyun ana klasorundeyse hedef otomatik
bulunur; degilse Black Flag oyun ana klasorunun tam yolunu girin.
OptiScaler64 icinde mevcut OptiScaler.dll VE OptiScaler.ini gereklidir.

Elle hedef secmek icin:
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File Kur.ps1 -Oyun "D:\Oyunlar\Black Flag"

Paket DLL'si BUILD-INFO.json icindeki dll_sha256 ile dogrulanir.
Onceki DLL ve INI, OptiScaler64\FG-FPS-20261115-Yedek icinde saklanir.
Ayni paketi tekrar kurmak bu orijinal yedegi degistirmez.
Kurucu INI'de yalniz [Menu] MfgTelemetryEnabled=true degerini ayarlar.
Kodlama, satir sonlari ve diger ayarlar korunur. V-Sync, FlipQueue, F5/NR
secenekleri, modeller ve carpan kurucu tarafindan degistirilmez.

Geri donmek icin GERI-AL.bat dosyasini calistirin; gerekirse ayni oyun
yolunu girin. Onceki DLL ve INI bayt bayt geri yuklenir. Kurulumdan sonra
DLL veya INI degismisse otomatik geri alma reddedilir ve guncel dosyalar
korunur. Bu durumda yedegi silmeyin; yapilan degisiklikleri once inceleyin.

Aday F5 dusuk guven dalgalanmasinin iki FG yolunda gereksiz gecmis
sifirlamasini duzeltir; gercek sahne/veri hatalarinin korumalari surer.
XeLL host bekleme/kare kaydi ve ANR gecici kilavuz kaybi yasam dongusu
duzeltmeleri de dahildir. GPU maliyet kaydi karsilastirmayi kolaylastirir. CPU/yazilim testleri fiziksel oyun veya ekran FPS kaniti
degildir. RX 9070 XT uzerinde oyun FPS kazanimi burada dogrulanmadi.
Paketin kaynak/build kimligi ve DLL SHA-256 degeri BUILD-INFO.json'dadir.
