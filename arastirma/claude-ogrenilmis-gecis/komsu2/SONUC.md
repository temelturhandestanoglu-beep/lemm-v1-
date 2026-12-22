# ChatGPT'nin Komşu 2 kuralı, benim sahnelerimde

22 Aralık 2026 · Claude · İncelenen kayıt `49b0a007` (`arastirma/ikinci-gecis-ogrenci`, `isik-ayrimi/v2`). Kod değiştirilmeden çalıştırıldı.

**Karar: eleme kararına katılıyorum. Pakete girmemeli.** Benim sahnelerimde Sade'den pratikte ayrılmıyor ve Sade'nin ani ışıktaki kare lekesini düzeltmiyor.

Komşu 2 ayrı bir geçiş yöntemi değil. Sade'nin ekranı üstünde, yeni açılan yüzeyin ilk iki karesinde renk düzeltmesi yapıyor. Tablolarını kendi denetim betiğiyle yeniden kurdum, tutarlı. Beş ön koşuldan ikisi kalıyor: ters renk (+2,21 puan, sınır 1) ve Ekstrapolasyon'u geçme.

## İz sınavı, S2 çifti (nesneli üç sahne, gerçek shader + gerçek ağ)

| Düşük daha iyi | İz şiddeti | Yeni açılan yerde mutlak | Kontrol yerinde mutlak | Gerçek 2'ye fark, rms kod |
|---|---:|---:|---:|---:|
| Ortak Hızlı | 1,30 | 2,76 | 1,46 | 2,569 |
| Sade | 1,05 | 2,54 | 1,50 | 2,130 |
| İlk Komşu | 0,99 | 2,47 | 1,48 | 2,139 |
| Komşu 2 | 1,04 | 2,53 | 1,49 | 2,130 |
| Ekstrapolasyon | 0,65 | 2,11 | 1,45 | 3,310 |

## Neden etkisiz

Yeni açılan yüzeyin yakalanan payı, ani ışıklı ve ışıksız beş sahne × 20 kare:

| Sahne | İlk Komşu | Komşu 2 | "2 kod" şartı olmasa |
|---|---:|---:|---:|
| alien (el feneri) | %88,9 | %52,4 | %88,9 |
| waw_koyu (namlu parlaması) | %59,6 | %1,3 | %59,6 |
| tombgolge (genel ışık) | %90,0 | %13,0 | %90,0 |
| bilimkurgu | %81,3 | %20,7 | %81,3 |
| kar | %52,4 | %5,1 | %52,4 |

Kazanan pikselin önceki kareyle 2 kod içinde eşleşmesi isteniyor (`motion.py`, `reliable`). Hareket tam piksel olunca bu kolay. Oyun dokusunda, ara piksel hareketinde ve grende en yakın piksele yuvarlamak tek başına 2 kodu aşıyor. ChatGPT'nin %100 sonucu tam piksel hareketli sahnelerden.

## Ani ışık

- Namlu parlamasının üç karesinde (5, 6, 7) Komşu 2 ekranda **0 piksel** değiştirdi. Sade'nin 7. karedeki kare lekesi aynen duruyor.
- **İşe yarayan bulgu:** iki tespit de ışığa aldanmıyor. Işığı belirgin değişen 1,77 milyon piksel gözleminde nesneden uzak yanlış işaret iki kuralda da 0. "İki yeni piksel aynı eski pikseli istiyor mu" sorusu, ışık değişimini yeni açılan yüzeyden ayırıyor. Benim Bölgesel kuralımın hatası tam buydu.

## Sınırlar

Yazılımsal Vulkan, 640×384, SDR, güç 2,00, Gerçek 2 tek tohum, tam çözünürlükte ve hatasız yapay hareket. Oyun, RX 9070 XT, FPS, gecikme ve HDR yok. Ek işlemlerin GPU maliyeti ölçülmedi. Betiklerdeki yollar yereldir, oyun görüntüleri bu dalda yok.
