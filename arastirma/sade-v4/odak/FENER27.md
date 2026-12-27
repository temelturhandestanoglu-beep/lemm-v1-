# Filament · ilk ayrılmış parlama ve gölge sınavı

**V3 kullanımda kalıyor.** Yeni 8 koşulun her birinde Filament, V3'e göre iz, dalga ve renk RMS ortalamalarını düşürdü. Aynı üç ölçüde altı eski V4 kontrolü de 8/8 sonuç verdi. Filament'in Echo karşısındaki kazancı daha sınırlı. İkinci ağda 60 Hz koşullarının ikisinde de renk RMS değeri Echo'dan yüksek. Yeni renk adımı ve taşma işaretleri kabulü engelliyor.

[Ön kayıt](LANTERN27.md) · [Seçim kuralı](SELECTION27.md) · [Seçim](evidence/selection27.json) · [Sabit liste](evidence/lantern27_method.json) · [Yakalama](evidence/lantern27_capture.json) · [Puanlar](evidence/lantern27_score.json)

Seçim fea42c5 ile GitHub araştırma dalına yazıldıktan sonra [iki ağ birlikte çalıştırıldı](capture27.py). 400×224, 20 kare, dört koşul, olay ve örtücüsüz eş, sekiz yöntem. İki yazılımsal Vulkan ağında 2560 yeni kare. İki günlük, yöntem dosyaları, adresler ve kimlikler doğrulandı. [İkinci puanlamada](lanternrun27.py) aynı ham görüntü dizileri kullanıldığında 3c791a0978d016e7e2ac09c63088f62b7e53a081d7b9300729b8dcc649f2d601 özeti aynen çıktı. İki puanlama tek yakalamaya ait.

## Her satırın kendi V3 değerine göre yüzde değişimi

|Ağ ve sahne|İz %|Dalga %|Renk RMS %|Yeni renk adımı|Taşma işareti|
|---|---:|---:|---:|---:|---:|
|A parlama 30 Hz|−71,54|−41,52|−35,82|201|58|
|A parlama 60 Hz|−78,84|−50,22|−55,02|158|43|
|A gölge 30 Hz|−76,69|−45,03|−40,59|297|18|
|A gölge 60 Hz|−79,37|−48,02|−46,32|197|1|
|B parlama 30 Hz|−51,28|−16,79|−14,66|267|217|
|B parlama 60 Hz|−58,67|−34,87|−24,96|282|82|
|B gölge 30 Hz|−60,21|−21,02|−18,11|389|407|
|B gölge 60 Hz|−65,73|−24,96|−21,99|269|135|

A, base ağı. B, alt ağı. V3'te renk farkları sabitken Filament'te 21769 değişim var. Bunların 19709'u bir kod, 2060'ı daha büyük. Echo'da bir kodu aşan 2303 adım, 832 taşma işareti var. Filament'te aynı sınırla 243 daha az adım ve 129 daha çok taşma işareti var. İşaret sayısı görsel onaylı halo sayısı değildir. Koyu bölge ve çizgilerde hem yatay hem düşey kenarların karesel hata toplamları her koşulda V3'ün altında. Her yöntemin örtücüsüz eşi kendisine aittir. Bu deney tek başına materyal kalitesini doğrulayamaz.

## En yüksek yerel kayıplar

- B gölge 30 Hz. 8. karede (229,146) için hareket hatası 1522 kod², V3 33 kod². Aynı noktanın 7. karesinde renk hatası 1445 kod², V3 17 kod². Her iki hatada Echo ile Filament aynı.
- B parlama 30 Hz. 7. karede (224,121) merkezli 5×5 pencerede hareket hatası toplamı V3 için 5196, Echo için 5497 ve Filament için 6292 kod². En yüksek kare ortalaması bir sonraki karede. 6505 merkezde toplam 125216, V3'te 137786 kod².
- B parlama ve gölge 60 Hz. Filament'in renk RMS hatası Echo'dan %0,37 ve %0,58 fazla. Filament'in iz ve dalga ortalaması her sekiz koşulda Echo'dan daha düşük.

Bu ilk sonuç yalnız önceden kilitlenen Filament için ayrılmıştı. Sonraki denemelerde aynı veriler geliştirme için kullanılabilir. [36 eski koşuldan](CREST26.md) ayrı tutulmalı. [Sabit NVIDIA sahnesi](STILL27.md) tek sahneyle sınırlı. Gerçek RX 9070 XT oyun testi, FPS, gecikme, uzun süreli kararlılık ve mikro takılma ölçümü yok. 2,00 ve 1,00 için bir çıkarım yapılamaz.
