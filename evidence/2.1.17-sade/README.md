# Lemmylevni 2.1.17 · Sade V1, V2 ve V3, Ton ve renk eşleme, OpenFG 0.1.3 (test)

> Bu deneme ayrı bir sürüm olarak yayımlanmadı. Sade V3, [2.1.18](../2.1.18/README.md) içinde Sade adıyla yer alıyor. İki oyunun kayıtları önceki test paketine aittir.

24 Aralık 2026 · [Kaynak kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ea48b704de73912175f1dfc24855f71175c049ae) · [Sınavlar ve elenen yöntemler](ARASTIRMA.md) · [Eski oyunlarda XeFG](ESKI-OYUNLAR.md) · [Oyun kayıtları](oyun-analizi/README.md) · [Temel sürüm](../2.1.17-ekstrapolasyon/README.md)

**Sade**, iki geçişi sırayla ölçen Ortak Hızlı’nın verisini kullanır, ekrana başka bir kuralla yazar. Amaç Gerçek 2 Geçiş’e yakın görüntü ve daha az hareket izi. Kare başına bir ağ çağrısı yapılır, yeni bekleme yoktur. Ağın girdisi 2.1.17 ile bayt bayt aynıdır. Menüde **Geçiş modu** listesinde üç geçici seçenek:

| Seçenek | Nedir | Gölgelendirici |
|---|---|---|
| **Sade V1** | 23 Aralık akşamı üç oyunda denenen. Görüntü beğenildi, FPS düştü. Karşılaştırma için | [`ea986d71`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ea986d71) paketiyle bayt bayt aynı |
| **Sade V2, hızlı** | V1’in görüntüsü birkaç basamak içinde, yazılım sürücüsünde üçte bir daha az iş | [`f62a7741`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/f62a7741) paketiyle bayt bayt aynı |
| **Sade V3, daha hızlı** | V2’nin görüntüsü, belleği daha az bekler ve daha az hesap yapar | [`b744cd7f`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b744cd7f) paketiyle bayt bayt aynı |

Eski test paketinin kayıtlı Sade ayarı V2 olarak açılır. V2 ve V3 açıkken ek bir resim tutulur (1440p’de 29,5 MB). Üç sürüm de NR hazırlanırken arka planda derlenir, oyunda geçiş yaparken görüntü donmaz; bu yüzden ilk açılışta NR birkaç saniye geç gelir. 22 Aralık’ın ilk Sade’si pakette yok.

**Ton ve renk eşleme**, NR’nin bölgeden bölgeye değişen ışık ve renk kaymasını geri alır, eklediği ayrıntıya dokunmaz. Var olan kaydırıcının içi değişti, yeni menü öğesi yok. Kapalı gelir. Yalnız yükseltme kullanmayan SDR oyunlarda çalışır (World at War, Call of Duty 2), Cronos’ta etkisi yoktur. [Sınavları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ea48b704de73912175f1dfc24855f71175c049ae/arastirma/renk/ton-esleme/SINAV.md)

## Paketler

| Derleme bitişi | Kayıt | Durum |
|---|---|---|
| **24 Aralık, 18:12** | [5dba0cd5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5dba0cd57ce243dc2ac42d4a2297559881c7886e) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51605872792) | **Güncel paket.** 12:03 paketinin üstüne Sade’nin beyaz çizgi koruması ve genel testte bulunan sekiz düzeltme. Oyunda denendi: “Genel olarak çok memnunum” |
| 24 Aralık, 12:03 | [e1430906](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e1430906) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51548093906) | Toplu paket. Sade V1, V2 ve V3 aynı menüde; Ton ve renk eşleme, OpenFG 0.1.3 ve OpenSR 0.1.4 içinde. Oyunda denenmedi, yerini sonraki paket aldı |
| 24 Aralık, 08:33 | [b744cd7f](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b744cd7f) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51513784348) | Sade V3’ün geldiği paket: aynı görüntü, aynı değerler daha az hesapla. Oyunda denenmedi, yerini toplu paket aldı. Paketi silindi |
| 24 Aralık, 07:15 | [73ec940f](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/73ec940f) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51503515988) | Aynı görüntü, ekran kartı belleği daha az bekliyor. Oyunda denenmedi, yerini sonraki paket aldı. Paketi silindi |
| 24 Aralık, 05:59 | [f62a7741](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/f62a7741) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51491238099) | Sade V2’nin geldiği paket: daha az işle aynı görüntü. OpenNR 0.8.1’in OpenFG 0.1.3 ve OpenSR 0.1.4’ü ilk kez bu pakette. Oyunda denenmedi, yerini sonraki paket aldı. Paketi silindi |
| 23 Aralık, 15:35 | [ea986d71](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ea986d71) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51328926902) | Sade V1’in geldiği paket. 23 Aralık akşamı üç oyunda denendi: görüntü beğenildi, eski oyunlarda FPS belirgin düştü. Görüntünün ölçüsü bu paket, karşılaştırma için duruyor |
| 23 Aralık, 09:05 | [fb3ff0e1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/fb3ff0e11e07aa08b1b4d45511e83739f7a5ae01) · [derleme ve kurulum testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51258750216) | Çok hızlı dönüşte, lekeli parlak duvarda karakterin yanında 2–3 karelik koyu benekler çiziyordu. Oyunda denenmedi, yerini sonraki paket aldı. Paketi silindi |
| 23 Aralık, 06:29 | [54c89277](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/54c8927736a3481ed7aa7e2e95b742ba453c0386) · [derleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51233752527) | Önceki kural. Yerini sonraki paket aldı, paketi silindi |
| 23 Aralık, 04:51 | [8044a9ec](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8044a9ecbd614b80f4b0cd98f4024cfbf062fd93) | Kenar onarımı namlu parlamasında XeFG karelerini bozuyordu. Paketi silindi |
| 23 Aralık, 00:51 | [543836c3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/543836c31f01e2c0b22e6ad23c07950406f7dcf6) | Ara paket. Son paket denetimi dosya indirmede kaldı. Paketi silindi |
| 22 Aralık, 23:27 | [53c9bb8d](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/53c9bb8d5310e22d76755636c6bec05806841698) | İlk paket. Hızın alt sınırı bu paket, karşılaştırma için duruyor |

24 Aralık gecesinin üç ara derlemesinin paketleri de silindi: [e52d3d5e](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e52d3d5e), [dcecebc9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/dcecebc9) ve [3d5421a7](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/3d5421a7). İlk ikisinde yeni açılan duvarda blok kenarları sıçrıyor, üçüncüsünde küçük resimde ayrıntı kayıyor.

**24 Aralık akşamı, Sade V3, RX 9070 XT.** World at War’da NR 13,2 ms, 60–62 gerçek kare; ilk Sade’nin hızı geri geldi. Cronos’ta 5,5 ms. Çökme, NR veya XeFG hatası yok. [Oyun kaydı](oyun-analizi/24-aralik.md)

**23 Aralık akşamı, bugünkü Sade V1, RX 9070 XT.** “Görüntü harika ama FPS düşüyor.” World at War’da NR 12,9 ms’den 16,0 ms’ye, gerçek kare 62’den 51’e. [Oyun kaydı ve neden](oyun-analizi/23-aralik.md)

**İlk paketin oyun denemesi, 22 Aralık, RX 9070 XT.** Cronos’ta 3,00 güçte, hızlı kamera dönüşünde kaskın bir önceki sınırı duvarda görünüyordu. “Bunun dışında görüntü çok güzel.” Ekstrapolasyon videosunda görülmedi. Üç oyunun günlüğünde NR veya XeFG hatası yok. [Oyun kayıtları](oyun-analizi/README.md)

## Genel test, 24 Aralık

Depo sahibinin isteği: genel test, hata testi, görüntü testi, özellikler birlikte çalışıyor mu. Sınırlar puanlamadan önce yazıldı. Yazılımsal, oyunda denenmedi. [Sonucun tamamı, tutmayan sınırlar dahil](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/arastirma/claude-ogrenilmis-gecis/arastirma/genel/GENEL-SONUC.md)

| Ortalama, düşük daha iyi | Sade V3 2,00 | Sade V3 3,00 | Ekstrapolasyon 2,00 / 3,00 | Ortak Hızlı 2,00 / 3,00 | Gerçek 2 |
|---|---:|---:|---:|---:|---:|
| Çizgi izi | **1,06** | **1,10** | 1,21 / 1,51 | 2,34 / 2,78 | 1,52 |
| Renk uzaklığı | **0,67** | **0,99** | 0,84 / 1,10 | 0,78 / 1,08 | – |
| Ton lekesi, en kötü kare | 2,59 | 3,31 | **1,22 / 1,60** | 3,58 / 4,53 | – |

- **Görüntü:** on sekiz yeni kesitte gözle görülen yeni kusur yok. Ton lekesi, tek karelik bir benek, düz duvardaki gren ve gerçek bir silah kesitindeki ayrıntı önceden yazılan sınırı aştı. En belirgini aşağıdaki açık gri şerit.
- **Açılışta çökme bulundu ve düzeltildi.** Oyun birkaç iş parçacığında aynı anda ekran kartını yoklarsa süreç çöküyordu. Paketin DLL’iyle gerçek bir programda, zorlama koşusunda 12:03 paketi 6’da 6 çöktü, bu paket 10’da 10 açıldı. OpenNR 0.8.1’de de var. Oyunda görülmüş bir çökme değil.
- **Aynı turda yedi düzeltme daha:** eksik kalan kancalar, FFX ve D3D11 kilitleri, iş parçacıkları arasında sızan işaretler, oyundan çıkışta çökme, ekran kartı yoklamasıyla yarış, geri gelmeyen dört ayar, Streamline’da yanlış NR boyutu.
- **Eski oyun yolu ilk kez gerçek bir programda baştan sona sınandı:** 32 bit köprü, hareket kılavuzu ve XeFG çalıştı, hata yok. Aynı yol 64 bit programda D3D12 hata ayıklama katmanı altında da hatasız.
- **Dayanıklılık:** dört uzun karma koşu ve 60 çözünürlük değişiminde hata yok, bellek büyümüyor. Eski ayar dosyaları açılıyor, hiçbir seçenek kendiliğinden açılmıyor.

## Beyaz çizgi koruması, 24 Aralık

Depo sahibinin isteği: köşelerde, karakterle dünya arasındaki parlak beyaz çizgi gitsin; görüntü bozulmasın, başka bozulma çıkmasın, FPS düşmesin.

- **Nasıl açılır:** Sade seçiliyken **Parlak kenar halelerini azalt**. Yeni menü öğesi yok. Aynı seçenek öbür yöntemlerde eski filtreyi çalıştırır. Kapalı gelir.
- **Neden:** iki geçiş üst üste gelince, sınırı yumuşatan pikseller hem figürden hem duvardan parlak çıkıyor. Eski filtre temiz ve düz bir çevre aradığı için gerçek NR görüntüsünde neredeyse hiç çalışmıyor.
- **Kural:** oyunun kendi karesinde figür sınırı bulunursa, piksel NR’nin parlak yana verdiğinden daha parlak olamaz. Yalnız iki pikselden ince çizgi ve yalnız parlaklık geri alınır.
- **Sonuç, 3,00:** çizginin göründüğü iki sahnede 6 basamaktan parlak piksel payı %1,5 → %0,1 ve %0,9 → %0. Sekiz gerçek resimde piksellerin en çok %0,54’ü 2 basamaktan çok değişti, ince ayrıntının en az %98,9’u yerinde. Kapalıyken ve Sade değilken görüntü 12:03 paketiyle bit bit aynı.
- **Tutmayan sınırlar:** 11 ölçünün ikisi iki sahnede; genel testte göze çarpan sınır pikseli dörtte bire değil, üçte bire indi. Kalanlar renkli dokunun kendi pikselleri, görünen beyaz çizgi yok. [Sınırlar, ilk hata ve sonuç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/arastirma/claude-ogrenilmis-gecis/arastirma/hale/SINAV.md)
- **Yük:** eski oyunlarda piksel başına okuma bugünkü filtreninkinin üçte birinden az. Cronos yolunda aynı ya da 2 fazla. Ekran kartı süresi ölçülmedi.
- **Almadığı:** iki pikselden geniş yumuşak ışıma ve ince direklerin parlaması. Işımayı da alan denemeler koyu çizgi yaptı.

## Toplu paketin son testi, 24 Aralık

Sınırlar sahneler puanlanmadan önce yazıldı. Hiç görülmemiş on sahne, Mochizuki’nin gerçek büyük modeli, 640 × 384. Yazılımsal. [Sınırlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/arastirma/claude-ogrenilmis-gecis/arastirma/claude-ogrenilmis-gecis/cizgi/SON-SINAV.md) · [Sonuç ve ham çıktılar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/arastirma/claude-ogrenilmis-gecis/arastirma/claude-ogrenilmis-gecis/cizgi/SON-SINAV-SONUC.md)

| Çizgi izi, düşük daha iyi | V1 | V2 = V3 | Gerçek 2 (2,00) | Ekstrapolasyon | Ortak Hızlı |
|---|---:|---:|---:|---:|---:|
| Cronos yolu, 2,00 | 0,38 | **0,38** | 0,62 | 0,55 | 1,68 |
| Cronos yolu, 3,00 | 0,41 | **0,40** | 0,62 | 0,68 | 2,08 |
| Eski oyun yolu, 2,00 | 0,30 | **0,28** | 0,60 | 0,53 | 1,48 |
| Eski oyun yolu, 3,00 | 0,31 | **0,29** | 0,60 | 0,65 | 1,91 |

- **Görüntü:** V1, 23 Aralık akşamının paketiyle bit bit aynı. V2’nin V1’den ayrılığı en çok olan sahnede ortalama 0,03 basamak. V3 ile V2 arasında 165 milyon değerden biri 1 basamak farklı.
- **Ekstrapolasyon’un önde olduğu yer:** ton lekesi (en kötü kare 0,58–0,79, Sade V2 0,91–1,36), renk uzaklığı ve Cronos yolunda titreme.
- **72 sınırın 68’i geçti.** Kalan dördü tek ölçü, tek sahne: koşan figürün arkasında NR’nin ince oynaması V2 ve V3’te V1’in 0,95’inin altında (0,28 / 0,32 basamak). Ayrıştırınca gerçek ayrıntı aynı çıktı (0,124 / 0,125), azalan V1’in hatası. Gölgelendiriciye dokunulmadı.
- **Stabilite:** beş yöntem arasındaki yirmi geçiş, her karede yöntem değişimi, eksik dosya, bozuk ve eksik hareket vektörü, ani ışık ve kesme. 6000 karelik koşuda ve 90 çözünürlük değişiminde hata yok, bellek büyümüyor. Vulkan doğrulaması uyarısız. Üç Sade kendi paketinin, Ortak Hızlı ve Ekstrapolasyon yayımlanan 2.1.17’nin motoruyla bit bit aynı.
- **Bulunan ve düzeltilen:** V2 ve V3’ün programları ilk seçildiklerinde oyunun çizim işinde derlenecekti, oyun saniyelerce donardı. Üçü de NR hazırlanırken arka planda derleniyor.

## 24 Aralık: aynı görüntü, daha az iş

Sade’nin yeni açılan yeri tamamlayan bölümü her pikselde yüzü aşkın yer okuyordu. Şimdi 16 × 16 piksellik blok başına bir kez hesaplanıyor, piksel çevresindeki dört bloktan okuyor. Adımlar arasındaki kopyalar da kalktı.

- **Görüntü:** önceki paketle karşılaştırıldı. Ağın girdisi bit bit aynı. Hiç görülmemiş yedi sahnede piksellerin en çok %0,19’u 255 basamakta 2’den çok ayrılıyor. 2560 × 1440’ta sekiz gerçek görüntüde en çok %0,34.
- **Yolda iki sınav kaldı, iki hata bulundu ve giderildi:** düz duvarda 9,5 basamağa varan blok kenarı ve küçük resimde ayrıntı kaybı. [Sınavlar, hatalar, denenip alınmayanlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/arastirma/claude-ogrenilmis-gecis/arastirma/claude-ogrenilmis-gecis/cizgi/HIZ-SONUC.md)
- **Bellek bekleme ve hesap:** ekran kartının çalışma grupları okuyup hesaplıyor, sonra yeniden okuyup bekliyordu. Artık okuyacaklarını baştan birlikte istiyorlar (07:15). Aynı değerler daha az işlemle bulunuyor (08:33, Sade V3). Üç paketin görüntüsü bit bit aynı; tek ayrılık 1280 × 720, 3,00’te 19 milyon değerden birinin 1 basamak oynaması.
- **Hız:** oyunda V3 ilk paketin düzeyinde çıktı ([24 Aralık kaydı](oyun-analizi/24-aralik.md)). Önceki hesap da bunu söylüyordu; hesap yolları birbirini tam tutmuyor (yazılım sürücüsünde %21 ağır, bellek trafiğinde eşit ya da hafif). V2, V3’ten yazılım sürücüsünde %11 ağır. Ekstrapolasyon’a kalan fark kapanmadı: 1440p’de tahminen 0,5–1 ms.
- **Kare yeniden kullanım** hızlı yöntemlerle durur. Ekstrapolasyon ile birlikte denendi: ağın yükü yarıya indi, ama eski sınırlar iz olarak geri geldi ve ani ışıkta renk bozuldu. Alınmadı.

## Görüntünün ölçüsü (23 Aralık paketi, bugünkü V1)

Hiç görülmemiş 16 sahne, Mochizuki’nin büyük modeli, 640 × 384. Bu kez gren, lekeli duvar, karede 69 piksele varan dönüş ve ani ışık da var. Kenar izi, düşük daha iyi:

| | İlk Sade | 09:05 paketi | 23 Aralık, 15:35 | Gerçek 2 (2,00) | Ekstrapolasyon |
|---|---:|---:|---:|---:|---:|
| Cronos yolu, 2,00 | 1,547 | 0,539 | **0,442** | 0,686 | 0,59 |
| Cronos yolu, 3,00 | 1,876 | 0,576 | **0,478** | 0,686 | 0,742 |
| Eski oyun yolu, 2,00 | 1,304 | 0,442 | **0,325** | 0,620 | 0,56 |
| Eski oyun yolu, 3,00 | 1,591 | 0,457 | **0,325** | 0,620 | 0,697 |

Önceden yazılan 42 sınırın 35’i geçti. Koyu benekler hiçbir sahnede çıkmadı. Beneğin bulunduğu sahnede tek pikseldeki en büyük sıçrama 22,7 koddan 7,2’ye indi (Ekstrapolasyon 9,8). [Ham sonuç ve geçmeyen yedi sınır](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/arastirma/claude-ogrenilmis-gecis/arastirma/claude-ogrenilmis-gecis/cizgi/SONUC-7.md)

**Depo sahibinin üç zorunlu ölçüsü**, 3,00, sınırların geldiği sahneler:

| Ölçü | Sınır | V1 | V2 = V3 |
|---|---:|---:|---:|
| Ortalama kenar izi | 2,836 | 2,578 | 2,570 |
| Açık duvar izi | 1,000 | 0,225 | 0,217 |
| Kask arkasındaki ton farkı | 1,351 | 0,951 | 0,952 |

## Bilinen eksikler

- **Eski oyunlarda koyu yüzeyde açık gri şerit.** Çok koyu bir yerin önünden figür ya da silah çekilince arkasında yaklaşık üç kare kalıyor (255 üzerinden olması gereken 9, görünen 25). Sade’nin üç sürümünde ve yayımlanan Ortak Hızlı’da var, Ekstrapolasyon’da yok. Denenen iki düzeltme başka sahneleri bozdu, alınmadı.
- DX12’de kare üretimi açıkken oyun aynı pencereye yeni bir komut kuyruğuyla ikinci bir görüntü zinciri kurarsa, kare üretimi eski kuyrukta kalıyor. OptiScaler’dan geliyor. Depo sahibinin günlüklerinde bu yolun izi yok.
- **Ani ışıkta lekeli duvarda hafif açık ve yeşilimsi lekeler**, birkaç kare. Ağın kendi cevabından geliyor, Ortak Hızlı da aynı girdiyi kullanıyor. Depo sahibi Black Flag Resynced’de iki yöntemde de karakterin siluetinde yeşilimsi leke gördüğünü söyledi. Aynı sebep olup olmadığı doğrulanmadı. Ayrı iş olarak ele alınacak.
- Yeni açılan yerde NR’nin ince ayrıntısı iki sahnede sınırın altında: ince direkler ve eski oyunda yürüyen karakter. Değerler 0,22–0,32 kod.
- Parlak duvarda 3,00’te şeridin tonu Gerçek 2’den 3,3 kod farklı, sınır 2,9. Önceki pakette 4,4.
- Altıncı sınavın dokulu sahnelerinde 2,00’ta Ekstrapolasyon ortalama izde çok az önde (1,735 / 1,773).
- Kameranın önünden hızla geçen yakın sütunlarda iz sürüyor.
- Gecikme güncel pakette ölçülmedi. V3 ile Ekstrapolasyon aynı sahnede karşılaştırılmadı.
- OpenSR ilk seçildiğinde programlarını derliyor, oyun yaklaşık 4 saniye donuyor.
- Genişliği 1440’tan küçük resimde (yükseltmenin performans kipi gibi) çok yoğun ayrıntıda V2 ve V3’ün V1’den farkı en büyük: bir sahnede piksellerin %0,54’ü 2 basamaktan çok.

## Pakette ayrıca

- **OpenFG 0.1.3 ve OpenSR 0.1.4**, [OpenNR 0.8.1](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler/releases/tag/v0.8.1-opennr)’den. İki kaynak işlemede sabit, DLL’leri GitHub derledi. 32 bit oyunlarda OpenFG artık menüde seçilebilir; önceki pakette ayarı kapalıydı ve menüde karşılığı yoktu. DirectX 9 köprüsüne 0.8.1’in üç düzeltmesi alındı. `nvngx_dlssg.dll` ve `nvngx_dlss.dll` (310.x, 64 bit) pakette yok, `KUR.bat` sorar. Oyunda denenmedi.

- **Altı çökme ve bellek düzeltmesi**: DX11 aygıt çıkışı, DX11 zincirinin iki kez sarılması, DXGI’de silinen nesneye yazma, FSR 4 bellek sızıntısı, FFX sürüm listesi, 0 × 0 pencere boyutu. İlk beşi ChatGPT’nin dalından alındı, altıncısının kuralı OptiScaler-F5-DLSSNR-Multipass’tan (#486). Altısının testi 2.1.17’de başarısız oluyor, düzeltmeyle geçiyor.
- **Kenar hareketini onar (test)**: hareket vektörü vermeyen oyunlarda XeFG için. Kapalı gelir. [Rapor](ESKI-OYUNLAR.md)

## Sıradaki adım

**2.1.18 adayını ChatGPT hazırlıyor** (depo sahibi, 24 Aralık 20:13). Aşağıdaki oyun denemeleri hâlâ açık.

0. Sade V3’te **Parlak kenar halelerini azalt** açık ve kapalı, aynı köşede.
1. World at War ve Call of Duty 2’de aynı yerde FPS: Sade V1, V2, V3, sonra Ekstrapolasyon.
2. Aynı oyunlarda OpenFG: menüde **FG Output → OpenFG**, kaydet, oyunu yeniden başlat.
3. Cronos’ta dünkü duvar, 3,00: V2 ve V3’ün görüntüsü V1’le aynı mı?
4. Ani ışıktaki yeşilimsi leke. Çalışma depo sahibinin isteğiyle durdu.

**Her şey oyunda stabil çıkarsa (depo sahibi, 24 Aralık 14:47):** Sade V1, V2 ve Ortak Hızlı çıkar, V3 tek Sade olarak kalır, öbür özellikler ana sürüme katılır ve 2.1.18 olarak yayımlanır. Yayımlama depo sahibinin ayrı onayıyla.

**2.1.18 için aday:** OptiScaler’ın 23 Aralık’taki çökme düzeltmesi, [`be683657`](https://github.com/optiscaler/OptiScaler/commit/be683657fe27881c91f7ed1d900cefa8e280c5bf) (#1379). Yükselticiyi dar yığınlı iş parçacığında başlatan oyunlar açılışta çöküyor. GPL-3.0, bizde yok.

Sade’nin kalıcı seçenek olup olmayacağına ve hangi sürümün kalacağına bu denemeden sonra depo sahibi karar verir. Öbür iki sürüm o zaman menüden ve paketten çıkar.
