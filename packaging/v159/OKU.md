# Lemmylevni 1.5.9

ZIP’i bir klasöre tamamen çıkar. Windows’ta `KUR.bat` dosyasını çalıştır ve oyun dosyasını seç. 1.5.8’den yükseltirken mevcut modu seçebilirsin. `TANI.bat` kurulu bileşenleri kontrol eder, `GERI-AL.bat` bir önceki kuruluma döner, `KALDIR.bat` kurulumu kaldırır.

ANR’ye verilen kamera projeksiyonu, derinlik türü, hareket ve HUD dokularının etkin bölgeleri düzeltildi. XeMFG renk ve HUD alanlarını aynı kaynak kareye bağlıyor. Intel’in kabul etmediği hareket ölçeğinde o kare için üretimi atlayıp sonraki uygun karede yeniden başlatabiliyor. D3D12 sunumunda beklemeye izin vermeyen çağrılar artık yazılımdaki zamanlama beklemesinden hemen dönüyor.

Mochizuki NR, XeFG, XeLL ve ANR B16 pakete dahildir. Mevcut model ağırlıklarını kullanabilirsin. Model ağırlıkları ayrıca sağlanır. Üretici bileşenlerinin sürümleri ve karmaları `BUILD-INFO.json` dosyasında bulunur.

Görüntü, zamanlama ve test ortamı için `OLCUM.md` ve `anr-b16-1080p.json` dosyalarını aç. Otomatik çekirdek testleri `TEST-SONUCLARI.json` içindedir. Bu sürümde RX 9070 XT üzerinde girişten ekrana gecikme ölçülmedi.
