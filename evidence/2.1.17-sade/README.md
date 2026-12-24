# Lemmylevni 2.1.17 · Sade, Ton ve renk eşleme, OpenFG 0.1.3 (test)

> Yayımlanmadı. Son paket oyunda henüz denenmedi. Aşağıdaki görüntü ölçümleri yazılımsaldır, RX 9070 XT sonucu değildir.

24 Aralık 2026 · [Kaynak dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1.17-sade-test) · [Sınavlar ve elenen yöntemler](ARASTIRMA.md) · [Eski oyunlarda XeFG](ESKI-OYUNLAR.md) · [Oyun kayıtları](oyun-analizi/README.md) · [Temel sürüm](../2.1.17-ekstrapolasyon/README.md)

**Sade**, iki geçişi sırayla ölçen Ortak Hızlı’nın verisini kullanır, ekrana başka bir kuralla yazar. Amaç Gerçek 2 Geçiş’e yakın görüntü ve daha az hareket izi. Menüde **Geçiş modu** listesinde geçici dördüncü seçenektir. Kare başına bir ağ çağrısı yapılır, yeni bekleme yoktur. Yalnız Sade açıkken ek bir resim tutulur (1440p’de 29,5 MB). Ağın girdisi 2.1.17 ile bayt bayt aynıdır.

**Ton ve renk eşleme**, NR’nin bölgeden bölgeye değişen ışık ve renk kaymasını geri alır, eklediği ayrıntıya dokunmaz. Var olan kaydırıcının içi değişti, yeni menü öğesi yok. Kapalı gelir. Yalnız yükseltme kullanmayan SDR oyunlarda çalışır (World at War, Call of Duty 2), Cronos’ta etkisi yoktur. [Sınavları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/work/lemmylevni-2.1.17-sade-test/arastirma/renk/ton-esleme/SINAV.md)

## Paketler

| Derleme bitişi | Kayıt | Durum |
|---|---|---|
| **24 Aralık, 08:33** | [b744cd7f](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b744cd7f) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51513784348) | **Güncel.** Aynı görüntü, aynı değerler daha az hesapla. OpenFG 0.1.3 ve OpenSR 0.1.4 içinde. Oyun denemesi bekleniyor |
| 24 Aralık, 07:15 | [73ec940f](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/73ec940f) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51503515988) | Aynı görüntü, ekran kartı belleği daha az bekliyor. Oyunda denenmedi, yerini güncel paket aldı |
| 24 Aralık, 05:59 | [f62a7741](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/f62a7741) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51491238099) | Sade daha az işle aynı görüntüyü veriyor. OpenNR 0.8.1’in OpenFG 0.1.3 ve OpenSR 0.1.4’ü ilk kez bu pakette. Oyunda denenmedi, yerini sonraki paket aldı |
| 23 Aralık, 15:35 | [ea986d71](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ea986d71) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51328926902) | 23 Aralık akşamı üç oyunda denendi: görüntü beğenildi, eski oyunlarda FPS belirgin düştü. Görüntünün ölçüsü bu paket, karşılaştırma için duruyor |
| 23 Aralık, 09:05 | [fb3ff0e1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/fb3ff0e11e07aa08b1b4d45511e83739f7a5ae01) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51258750216) | Çok hızlı dönüşte, lekeli parlak duvarda karakterin yanında 2–3 karelik koyu benekler çiziyordu. Oyunda denenmedi, yerini sonraki paket aldı. Paketi silindi |
| 23 Aralık, 06:29 | [54c89277](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/54c8927736a3481ed7aa7e2e95b742ba453c0386) · [derleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51233752527) | Önceki kural. Yerini sonraki paket aldı, paketi silindi |
| 23 Aralık, 04:51 | [8044a9ec](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8044a9ecbd614b80f4b0cd98f4024cfbf062fd93) | Kenar onarımı namlu parlamasında XeFG karelerini bozuyordu. Paketi silindi |
| 23 Aralık, 00:51 | [543836c3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/543836c31f01e2c0b22e6ad23c07950406f7dcf6) | Ara paket. Son paket denetimi dosya indirmede kaldı. Paketi silindi |
| 22 Aralık, 23:27 | [53c9bb8d](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/53c9bb8d5310e22d76755636c6bec05806841698) | İlk paket. Hızın alt sınırı bu paket, karşılaştırma için duruyor |

24 Aralık gecesinin ara derlemeleri kullanılmasın: [e52d3d5e](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e52d3d5e), [dcecebc9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/dcecebc9) ve [3d5421a7](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/3d5421a7). İlk ikisinde yeni açılan duvarda blok kenarları sıçrıyor, üçüncüsünde küçük resimde ayrıntı kayıyor.

**23 Aralık akşamı, güncelden önceki paket, RX 9070 XT.** “Görüntü harika ama FPS düşüyor.” World at War’da NR 12,9 ms’den 16,0 ms’ye, gerçek kare 62’den 51’e. [Oyun kaydı ve neden](oyun-analizi/23-aralik.md)

**İlk paketin oyun denemesi, 22 Aralık, RX 9070 XT.** Cronos’ta 3,00 güçte, hızlı kamera dönüşünde kaskın bir önceki sınırı duvarda görünüyordu. “Bunun dışında görüntü çok güzel.” Ekstrapolasyon videosunda görülmedi. Üç oyunun günlüğünde NR veya XeFG hatası yok. [Oyun kayıtları](oyun-analizi/README.md)

## 24 Aralık: aynı görüntü, daha az iş

Sade’nin yeni açılan yeri tamamlayan bölümü her pikselde yüzü aşkın yer okuyordu. Şimdi 16 × 16 piksellik blok başına bir kez hesaplanıyor, piksel çevresindeki dört bloktan okuyor. Adımlar arasındaki kopyalar da kalktı.

- **Görüntü:** önceki paketle karşılaştırıldı. Ağın girdisi bit bit aynı. Hiç görülmemiş yedi sahnede piksellerin en çok %0,19’u 255 basamakta 2’den çok ayrılıyor. 2560 × 1440’ta sekiz gerçek görüntüde en çok %0,34.
- **Yolda iki sınav kaldı, iki hata bulundu ve giderildi:** düz duvarda 9,5 basamağa varan blok kenarı ve küçük resimde ayrıntı kaybı. [Sınavlar, hatalar, denenip alınmayanlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/arastirma/claude-ogrenilmis-gecis/arastirma/claude-ogrenilmis-gecis/cizgi/HIZ-SONUC.md)
- **Bellek bekleme ve hesap:** ekran kartının çalışma grupları okuyup hesaplıyor, sonra yeniden okuyup bekliyordu. Artık okuyacaklarını baştan birlikte istiyorlar (07:15). Aynı değerler daha az işlemle bulunuyor (güncel). Üç paketin görüntüsü bit bit aynı; tek ayrılık 1280 × 720, 3,00’te 19 milyon değerden birinin 1 basamak oynaması.
- **Hız ölçülmedi.** Hesaba göre ilk paketin düzeyinde; hesap yolları birbirini tam tutmuyor (yazılım sürücüsünde %21 ağır, bellek trafiğinde eşit ya da hafif). Ekstrapolasyon’a kalan fark kapanmadı: 1440p’de tahminen 0,5–1 ms.
- **Kare yeniden kullanım** hızlı yöntemlerle durur. Ekstrapolasyon ile birlikte denendi: ağın yükü yarıya indi, ama eski sınırlar iz olarak geri geldi ve ani ışıkta renk bozuldu. Alınmadı.

## Görüntünün ölçüsü (23 Aralık paketi)

Hiç görülmemiş 16 sahne, Mochizuki’nin büyük modeli, 640 × 384. Bu kez gren, lekeli duvar, karede 69 piksele varan dönüş ve ani ışık da var. Kenar izi, düşük daha iyi:

| | İlk Sade | 09:05 paketi | 23 Aralık, 15:35 | Gerçek 2 (2,00) | Ekstrapolasyon |
|---|---:|---:|---:|---:|---:|
| Cronos yolu, 2,00 | 1,547 | 0,539 | **0,442** | 0,686 | 0,59 |
| Cronos yolu, 3,00 | 1,876 | 0,576 | **0,478** | 0,686 | 0,742 |
| Eski oyun yolu, 2,00 | 1,304 | 0,442 | **0,325** | 0,620 | 0,56 |
| Eski oyun yolu, 3,00 | 1,591 | 0,457 | **0,325** | 0,620 | 0,697 |

Önceden yazılan 42 sınırın 35’i geçti. Koyu benekler hiçbir sahnede çıkmadı. Beneğin bulunduğu sahnede tek pikseldeki en büyük sıçrama 22,7 koddan 7,2’ye indi (Ekstrapolasyon 9,8). [Ham sonuç ve geçmeyen yedi sınır](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/arastirma/claude-ogrenilmis-gecis/arastirma/claude-ogrenilmis-gecis/cizgi/SONUC-7.md)

**Depo sahibinin üç zorunlu ölçüsü**, 3,00, sınırların geldiği sahneler:

| Ölçü | Sınır | Güncel |
|---|---:|---:|
| Ortalama kenar izi | 2,836 | 2,570 |
| Açık duvar izi | 1,000 | 0,217 |
| Kask arkasındaki ton farkı | 1,351 | 0,952 |

## Bilinen eksikler

- **Ani ışıkta lekeli duvarda hafif açık ve yeşilimsi lekeler**, birkaç kare. Ağın kendi cevabından geliyor, Ortak Hızlı da aynı girdiyi kullanıyor. Depo sahibi Black Flag Resynced’de iki yöntemde de karakterin siluetinde yeşilimsi leke gördüğünü söyledi. Aynı sebep olup olmadığı doğrulanmadı. Ayrı iş olarak ele alınacak.
- Yeni açılan yerde NR’nin ince ayrıntısı iki sahnede sınırın altında: ince direkler ve eski oyunda yürüyen karakter. Değerler 0,22–0,32 kod.
- Parlak duvarda 3,00’te şeridin tonu Gerçek 2’den 3,3 kod farklı, sınır 2,9. Önceki pakette 4,4.
- Altıncı sınavın dokulu sahnelerinde 2,00’ta Ekstrapolasyon ortalama izde çok az önde (1,735 / 1,773).
- Kameranın önünden hızla geçen yakın sütunlarda iz sürüyor.
- FPS, gecikme ve ekran kartı süresi güncel pakette ölçülmedi.
- Genişliği 1440’tan küçük resimde (yükseltmenin performans kipi gibi) çok yoğun ayrıntıda önceki paketten fark en büyük: bir sahnede piksellerin %0,54’ü 2 basamaktan çok.

## Pakette ayrıca

- **OpenFG 0.1.3 ve OpenSR 0.1.4**, [OpenNR 0.8.1](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler/releases/tag/v0.8.1-opennr)’den. İki kaynak işlemede sabit, DLL’leri GitHub derledi. 32 bit oyunlarda OpenFG artık menüde seçilebilir; önceki pakette ayarı kapalıydı ve menüde karşılığı yoktu. DirectX 9 köprüsüne 0.8.1’in üç düzeltmesi alındı. `nvngx_dlssg.dll` ve `nvngx_dlss.dll` (310.x, 64 bit) pakette yok, `KUR.bat` sorar. Oyunda denenmedi.

- **Altı çökme ve bellek düzeltmesi**: DX11 aygıt çıkışı, DX11 zincirinin iki kez sarılması, DXGI’de silinen nesneye yazma, FSR 4 bellek sızıntısı, FFX sürüm listesi, 0 × 0 pencere boyutu. İlk beşi ChatGPT’nin dalından alındı, altıncısının kuralı OptiScaler-F5-DLSSNR-Multipass’tan (#486). Altısının testi 2.1.17’de başarısız oluyor, düzeltmeyle geçiyor.
- **Kenar hareketini onar (test)**: hareket vektörü vermeyen oyunlarda XeFG için. Kapalı gelir. [Rapor](ESKI-OYUNLAR.md)

## Sıradaki adım

1. World at War ve Call of Duty 2’de aynı yerde FPS: Sade, sonra Ekstrapolasyon.
2. Aynı oyunlarda OpenFG: menüde **FG Output → OpenFG**, kaydet, oyunu yeniden başlat.
3. Cronos’ta dünkü duvar, 3,00: görüntü önceki paketle aynı mı?
4. Ani ışıktaki yeşilimsi leke. Çalışma depo sahibinin isteğiyle durdu.

Sade’nin kalıcı seçenek olup olmayacağına bu denemeden sonra depo sahibi karar verir.
