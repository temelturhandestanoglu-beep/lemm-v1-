# Lemmylevni 2.3.1 final

Tam kurulum paketi; özel Lemmylevni çekirdeğini, Mochizuki NR'yi, mevcut kare
üretimi sağlayıcılarını ve 32/64 bit oyun köprülerini birlikte içerir.
2.3.0 final kaynak tabanının devamıdır.

## Kurulum ve yükseltme

1. Oyunu ve açık kurulum aracını kapat.
2. Arşivin tamamını oyun klasöründen ayrı bir klasöre aç.
3. `KUR.bat` dosyasını çalıştır ve oyunun gerçek çalıştırılabilir dosyasını seç.
4. 2.3.0 veya 2.2.0 candidate.4 kurulumunu yükseltmek için aynı oyunu seç.
   Mevcut NR/ANR/OptiScaler/MFG ayarları, özel modeller ve Daniel dosyaları korunur.
5. Oyunu aç. Menü başlığında `Lemmylevni 2.3.1 final` görünür.

Kurucu oyun mimarisine ve API yoluna göre gereken dosyaları yerleştirir.
Onarma ve geri alma işlemleri aynı kurulum aracından yapılır. `KALDIR.bat`,
önceki oyun dosyalarını geri yüklerken sonradan eklenen kullanıcı modellerini
ve güncel kişisel ayarları korur.

## Sürüm kapsamı

- 2.3.0'daki native derinlik, F5 Match/Smooth, sunum ve hata toparlama
  düzeltmeleri korunur. 2.3.1 değişiklikleri `2.3.1-YENILIKLER.md` içindedir.
- NR çözünürlüğü, model ve kalite seçenekleri, Fast/Interleaved tercihleri,
  FG çarpanları ve Türkçe arayüz korunur.
- ANR B20, MFG Unlocker 1.7.2 (DLL sürümü 1.7.2.19) ve mevcut Intel
  XeSS/XeFG/XeLL bileşenleri sürdürülür.
- MFG Unlocker x64 bileşenidir. 32 bit oyunların mevcut x64 yardımcı runtime
  yolu korunur; kurucu doğru yerleşimi seçer.

Mevcut API/sağlayıcı yolları `FG-UYUMLULUK.md`, bilinen sınırlar
`KNOWN-LIMITATIONS.md` dosyasındadır.

## Daniel / NeuralHub

Çalışan Daniel kurulumu ve kullanıcıya ait FG modeli yükseltmede korunur.
NeuralHub henüz kurulmadıysa `DANIEL-KURULUM.md` içindeki normal kurulum
adımlarını kullan. Değiştirilmemiş `Ekler/NeuralHub_v0.10.0-pre.1.zip` isteğe
bağlı yardımcıdır; `KUR.bat` bu yükleyiciyi kendiliğinden çalıştırmaz.

## Paket kimliği

`SOURCE_REVISION.txt` kaynak commit'ini belirtir. `BUILD-INFO.json`, kurucu
manifesti ve `evidence/2.3.1/` aynı kaynak kimliğine bağlanır. Çekirdek, Mochizuki
runtime, x64 yardımcı host ve üç x86 proxy bu kaynak revizyonundan yeniden
üretilir. Kaynak geçmişi `SOURCE-RECOVERY.md`, doğrulama kayıtlarının kapsamı
`OLCUM.md` içindedir.
