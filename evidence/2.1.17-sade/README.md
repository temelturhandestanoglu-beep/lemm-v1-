# Lemmylevni 2.1.17 · Sade (test)

> Yayımlanmadı. Son paket oyunda henüz denenmedi. Aşağıdaki görüntü ölçümleri yazılımsaldır, RX 9070 XT sonucu değildir.

23 Aralık 2026 · [Kaynak dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1.17-sade-test) · [Sınavlar ve elenen yöntemler](ARASTIRMA.md) · [Eski oyunlarda XeFG](ESKI-OYUNLAR.md) · [Oyun kayıtları](oyun-analizi/README.md) · [Temel sürüm](../2.1.17-ekstrapolasyon/README.md)

**Sade**, iki geçişi sırayla ölçen Ortak Hızlı’nın verisini kullanır, ekrana başka bir kuralla yazar. Amaç Gerçek 2 Geçiş’e yakın görüntü ve daha az hareket izi. Menüde **Geçiş modu** listesinde geçici dördüncü seçenektir. Kare başına bir ağ çağrısı yapılır, yeni arabellek ve bekleme yoktur. Ağın girdisi 2.1.17 ile bayt bayt aynıdır.

## Paketler

| Derleme bitişi | Kayıt | Durum |
|---|---|---|
| **23 Aralık, 09:05** | [fb3ff0e1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/fb3ff0e11e07aa08b1b4d45511e83739f7a5ae01) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51258750216) | **Güncel.** Oyun denemesi bekleniyor |
| 23 Aralık, 06:29 | [54c89277](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/54c8927736a3481ed7aa7e2e95b742ba453c0386) · [derleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51233752527) | Önceki kural. Yerini güncel paket aldı, paketi silindi |
| 23 Aralık, 04:51 | [8044a9ec](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8044a9ecbd614b80f4b0cd98f4024cfbf062fd93) | Kenar onarımı namlu parlamasında XeFG karelerini bozuyordu. Paketi silindi |
| 23 Aralık, 00:51 | [543836c3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/543836c31f01e2c0b22e6ad23c07950406f7dcf6) | Ara paket. Son paket denetimi dosya indirmede kaldı. Paketi silindi |
| 22 Aralık, 23:27 | [53c9bb8d](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/53c9bb8d5310e22d76755636c6bec05806841698) | İlk paket. Oyunda denenen tek paket, karşılaştırma için duruyor |

**İlk paketin oyun denemesi, 22 Aralık, RX 9070 XT.** Cronos’ta 3,00 güçte, hızlı kamera dönüşünde kaskın bir önceki sınırı duvarda görünüyordu. “Bunun dışında görüntü çok güzel.” Ekstrapolasyon videosunda görülmedi. Üç oyunun günlüğünde NR veya XeFG hatası yok. [Oyun kayıtları](oyun-analizi/README.md)

## Güncel paketin sonucu

Hiç görülmemiş 10 sahne, Mochizuki’nin büyük modeli, 640 × 384. Kenar izi, düşük daha iyi:

| | İlk Sade | 06:29 paketi | Güncel | Gerçek 2 (2,00) | Ekstrapolasyon |
|---|---:|---:|---:|---:|---:|
| 2,00 ortalama | 2,789 | 2,083 | 1,919 | 2,288 | **1,735** |
| 3,00 ortalama | 3,122 | 2,178 | **2,032** | 2,288 | 2,139 |
| 3,00 açık duvar | 2,482 | 1,434 | **0,857** | 1,577 | 1,481 |
| 3,00 kask, düz gri duvar | 1,853 | 0,558 | **0,305** | 0,654 | 0,596 |

Önceden yazılan 35 sınırın 34’ü geçti. [Ham sonuç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/349ecb0d1fbe7b3a9d8ff602014df0fb05305dab/arastirma/claude-ogrenilmis-gecis/cizgi/SONUC-6.md)

**Depo sahibinin üç zorunlu ölçüsü**, 3,00, sınırların geldiği sahneler:

| Ölçü | Sınır | Güncel |
|---|---:|---:|
| Ortalama kenar izi | 2,836 | 2,676 |
| Açık duvar izi | 1,000 | 0,509 |
| Kask arkasındaki ton farkı | 1,351 | 1,081 |

## Bilinen eksikler

- 2,00’ta Ekstrapolasyon ortalama izde hâlâ önde. Fark dokulu zeminden geliyor, düz duvarda Sade önde.
- Kameranın önünden hızla geçen yakın sütunlarda iz sürüyor.
- Yeni sahnelerde bir kask sahnesinin ton farkı 0,619, sınır 0,536.
- Önceki sınavların sahnelerinde de aşılan sınırlar var. 3,00’te dört kask sahnesinin ton farkı, en büyüğü 2,025, sınır 1,365. 2,00’ta parmaklık önünde dönerken oynama 0,903, sınır 0,881. Ötekiler küçük, hepsi ham sonuçta yazılı.
- Ton farkı Gerçek 2’ye göre ölçülüyor ve Gerçek 2 o şeritte kendi gölgesini bırakıyor. Şeridin çevresinden farkı dokuz sahnenin yedisinde ilk Sade’den az. Bu bir açıklama, sınırı geçti saymak için gerekçe değil.
- FPS, gecikme ve ekran kartı süresi güncel pakette ölçülmedi. Yeni açılan yerlerde piksel başına okuma arttı.

## Pakette ayrıca

- **Altı çökme ve bellek düzeltmesi**: DX11 aygıt çıkışı, DX11 zincirinin iki kez sarılması, DXGI’de silinen nesneye yazma, FSR 4 bellek sızıntısı, FFX sürüm listesi, 0 × 0 pencere boyutu. İlk beşi ChatGPT’nin dalından alındı, altıncısının kuralı OptiScaler-F5-DLSSNR-Multipass’tan (#486). Altısının testi 2.1.17’de başarısız oluyor, düzeltmeyle geçiyor.
- **Kenar hareketini onar (test)**: hareket vektörü vermeyen oyunlarda XeFG için. Kapalı gelir. [Rapor](ESKI-OYUNLAR.md)

## Sıradaki adım

1. Cronos’ta aynı yer, düz duvar önünde kamera dönüşü. 2,00, sonra 3,00. Ekstrapolasyon ile karşılaştırma.
2. Aynı sahnede FPS, Sade ve Ortak Hızlı.
3. World at War veya Call of Duty 2’de kenar onarımı açık ve kapalı.

Sade’nin kalıcı seçenek olup olmayacağına bu denemeden sonra depo sahibi karar verir.
