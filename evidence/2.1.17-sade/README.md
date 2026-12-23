# Lemmylevni 2.1.17 · Sade ve Ton ve renk eşleme (test)

> Yayımlanmadı. Son paket oyunda henüz denenmedi. Aşağıdaki görüntü ölçümleri yazılımsaldır, RX 9070 XT sonucu değildir.

23 Aralık 2026 · [Kaynak dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1.17-sade-test) · [Sınavlar ve elenen yöntemler](ARASTIRMA.md) · [Eski oyunlarda XeFG](ESKI-OYUNLAR.md) · [Oyun kayıtları](oyun-analizi/README.md) · [Temel sürüm](../2.1.17-ekstrapolasyon/README.md)

**Sade**, iki geçişi sırayla ölçen Ortak Hızlı’nın verisini kullanır, ekrana başka bir kuralla yazar. Amaç Gerçek 2 Geçiş’e yakın görüntü ve daha az hareket izi. Menüde **Geçiş modu** listesinde geçici dördüncü seçenektir. Kare başına bir ağ çağrısı yapılır, yeni arabellek ve bekleme yoktur. Ağın girdisi 2.1.17 ile bayt bayt aynıdır.

**Ton ve renk eşleme**, NR’nin bölgeden bölgeye değişen ışık ve renk kaymasını geri alır, eklediği ayrıntıya dokunmaz. Var olan kaydırıcının içi değişti, yeni menü öğesi yok. Kapalı gelir. Yalnız yükseltme kullanmayan SDR oyunlarda çalışır (World at War, Call of Duty 2), Cronos’ta etkisi yoktur. [Sınavları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/work/lemmylevni-2.1.17-sade-test/arastirma/renk/ton-esleme/SINAV.md)

## Paketler

| Derleme bitişi | Kayıt | Durum |
|---|---|---|
| **23 Aralık, 15:35** | [ea986d71](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ea986d71) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51328926902) | **Güncel.** Benek düzeltmesi, Ton ve renk eşleme aynı pakette. Oyun denemesi bekleniyor |
| 23 Aralık, 09:05 | [fb3ff0e1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/fb3ff0e11e07aa08b1b4d45511e83739f7a5ae01) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51258750216) | Çok hızlı dönüşte, lekeli parlak duvarda karakterin yanında 2–3 karelik koyu benekler çiziyordu. Oyunda denenmedi, yerini güncel paket aldı. Paketi silindi |
| 23 Aralık, 06:29 | [54c89277](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/54c8927736a3481ed7aa7e2e95b742ba453c0386) · [derleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51233752527) | Önceki kural. Yerini güncel paket aldı, paketi silindi |
| 23 Aralık, 04:51 | [8044a9ec](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8044a9ecbd614b80f4b0cd98f4024cfbf062fd93) | Kenar onarımı namlu parlamasında XeFG karelerini bozuyordu. Paketi silindi |
| 23 Aralık, 00:51 | [543836c3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/543836c31f01e2c0b22e6ad23c07950406f7dcf6) | Ara paket. Son paket denetimi dosya indirmede kaldı. Paketi silindi |
| 22 Aralık, 23:27 | [53c9bb8d](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/53c9bb8d5310e22d76755636c6bec05806841698) | İlk paket. Oyunda denenen tek paket, karşılaştırma için duruyor |

**İlk paketin oyun denemesi, 22 Aralık, RX 9070 XT.** Cronos’ta 3,00 güçte, hızlı kamera dönüşünde kaskın bir önceki sınırı duvarda görünüyordu. “Bunun dışında görüntü çok güzel.” Ekstrapolasyon videosunda görülmedi. Üç oyunun günlüğünde NR veya XeFG hatası yok. [Oyun kayıtları](oyun-analizi/README.md)

## Güncel paketin sonucu

Hiç görülmemiş 16 sahne, Mochizuki’nin büyük modeli, 640 × 384. Bu kez gren, lekeli duvar, karede 69 piksele varan dönüş ve ani ışık da var. Kenar izi, düşük daha iyi:

| | İlk Sade | 09:05 paketi | Güncel | Gerçek 2 (2,00) | Ekstrapolasyon |
|---|---:|---:|---:|---:|---:|
| Cronos yolu, 2,00 | 1,547 | 0,539 | **0,442** | 0,686 | 0,59 |
| Cronos yolu, 3,00 | 1,876 | 0,576 | **0,478** | 0,686 | 0,742 |
| Eski oyun yolu, 2,00 | 1,304 | 0,442 | **0,325** | 0,620 | 0,56 |
| Eski oyun yolu, 3,00 | 1,591 | 0,457 | **0,325** | 0,620 | 0,697 |

Önceden yazılan 42 sınırın 35’i geçti. Koyu benekler hiçbir sahnede çıkmadı. Beneğin bulunduğu sahnede tek pikseldeki en büyük sıçrama 22,7 koddan 7,2’ye indi (Ekstrapolasyon 9,8). [Ham sonuç ve geçmeyen yedi sınır](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/arastirma/claude-ogrenilmis-gecis/arastirma/claude-ogrenilmis-gecis/cizgi/SONUC-7.md)

**Depo sahibinin üç zorunlu ölçüsü**, 3,00, sınırların geldiği sahneler:

| Ölçü | Sınır | Güncel |
|---|---:|---:|
| Ortalama kenar izi | 2,836 | 2,578 |
| Açık duvar izi | 1,000 | 0,225 |
| Kask arkasındaki ton farkı | 1,351 | 0,951 |

## Bilinen eksikler

- **Ani ışıkta lekeli duvarda hafif açık ve yeşilimsi lekeler**, birkaç kare. Ağın kendi cevabından geliyor, Ortak Hızlı da aynı girdiyi kullanıyor. Depo sahibi Black Flag Resynced’de iki yöntemde de karakterin siluetinde yeşilimsi leke gördüğünü söyledi. Aynı sebep olup olmadığı doğrulanmadı. Ayrı iş olarak ele alınacak.
- Yeni açılan yerde NR’nin ince ayrıntısı iki sahnede sınırın altında: ince direkler ve eski oyunda yürüyen karakter. Değerler 0,22–0,32 kod.
- Parlak duvarda 3,00’te şeridin tonu Gerçek 2’den 3,3 kod farklı, sınır 2,9. Önceki pakette 4,4.
- Altıncı sınavın dokulu sahnelerinde 2,00’ta Ekstrapolasyon ortalama izde çok az önde (1,735 / 1,773).
- Kameranın önünden hızla geçen yakın sütunlarda iz sürüyor.
- FPS, gecikme ve ekran kartı süresi güncel pakette ölçülmedi. Yeni açılan yerlerde piksel başına okuma 2.1.17’den fazla.

## Pakette ayrıca

- **Altı çökme ve bellek düzeltmesi**: DX11 aygıt çıkışı, DX11 zincirinin iki kez sarılması, DXGI’de silinen nesneye yazma, FSR 4 bellek sızıntısı, FFX sürüm listesi, 0 × 0 pencere boyutu. İlk beşi ChatGPT’nin dalından alındı, altıncısının kuralı OptiScaler-F5-DLSSNR-Multipass’tan (#486). Altısının testi 2.1.17’de başarısız oluyor, düzeltmeyle geçiyor.
- **Kenar hareketini onar (test)**: hareket vektörü vermeyen oyunlarda XeFG için. Kapalı gelir. [Rapor](ESKI-OYUNLAR.md)

## Sıradaki adım

1. Cronos’ta aynı yer, düz duvar önünde kamera dönüşü. 2,00, sonra 3,00. Ekstrapolasyon ile karşılaştırma.
2. Aynı sahnede FPS, Sade ve Ortak Hızlı.
3. World at War veya Call of Duty 2’de **Ton ve renk eşleme** 0 ve 1, sonra kenar onarımı açık ve kapalı.
4. Ani ışıktaki yeşilimsi leke.

Sade’nin kalıcı seçenek olup olmayacağına bu denemeden sonra depo sahibi karar verir.
