# Genel sınav, 24 Aralık 2026 (sınır yazımı, 16:10)

Depo sahibinin isteği (15:57): paket çıktıktan sonra genel test, hata testi, görüntü testi, özellikler birbiriyle uyumlu mu, yeni özelliklerde sıkıntı var mı.
15:58: görüntü testi yalnız Sade V3 için, yanında Ekstrapolasyon ve Gerçek 2.

Yeni sahneler ağdan geçmeden önce yazıldı. Bir kez puanlanır; tutmayan sınır "geçti" yazılmaz. Yazılımsal ölçümdür, oyun ve RX 9070 XT değildir.

## 1. Görüntü: Sade V3, 2,00 ve 3,00, hale koruyucusu kapalı ve açık

Mochi'nin gerçek büyük ağı, 640×384. Yeni tohum, duvar, figür ve kamera yolları.

- **Cronos yolu**, 6 × 12 kare (`genel_veri.py`): karanlık tünelde arkadan kayan lambalar, vektörü olmayan yağmur, öndeki ince direkler, birinci şahıs silahta karede 60 piksel dönüş, dikey kamera ve yatay basamaklar, ters yönde koşup kesişen iki kişi
- **Eski oyun yolu**, 4 × 10 kare (`genel_veri2.py`): sık çimen, parlak gök ve koyu yer sınırı, iki karelik yerel patlama ve kamera sarsıntısı, World at War karesi önünde figür
- **Gerçek resim**, 8 × 8 kare (`genel_gercek.py`): altı oyun ve örnek resminden yeni kesit (lamba, kıvılcım, yumuşak renk geçişi, koridor, bar, menü yazısı) ve depo sahibinin World at War'da art arda kaydettiği iki gerçek kesit (dürbünlü silah, merdiven; vektör akıştan hesaplanır, oyundaki gibi)

Vektörler `vektor.py` ile denetlendi: taşınan önceki kare görünen yerde gren düzeyinde tutuyor.

Karşılaştırma: Gerçek 2, Ekstrapolasyon. Ortak Hızlı da ölçülür, çünkü her şey stabil çıkarsa yerini Sade V3 alacak.

| | Ölçü | Sınır |
|---|---|---|
| 1 | Çizgi izi, on çizilmiş sahne | ortalama Gerçek 2'den ve Ekstrapolasyon'dan büyük değil; her sahnede en çok max(1,00 ; 1,1 × Gerçek 2 ; 1,1 × Ekstrapolasyon) |
| 2 | Ton lekesi, en kötü kare | her sahnede en çok Ortak Hızlı ve en çok 2,5 basamak |
| 3 | Benek: tek piksel sıçraması, en büyüğü | her sahnede en çok 1,15 × max(Gerçek 2, Ekstrapolasyon, Ortak Hızlı) |
| 4 | Renk uzaklığı (Gerçek 2'ye) | ortalama en çok Ortak Hızlı; her sahnede L, a, b kayması en çok 1,0 |
| 5 | Ayrıntı | çizilmiş: uzak duvarda her sahnede en az 0,9 × Ortak Hızlı. Gerçek resim: NR'nin ince ayrıntısından Gerçek 2 ile aynı olan pay her kesitte en az 0,85 |
| 6 | Titreme | çizilmiş: ortalama en çok 1,02 × Ortak Hızlı. Gerçek resim: her kesitte en çok 1,1 × max(Ortak Hızlı, Ekstrapolasyon) |
| 7 | Hale koruyucusu açıkken | 1–6 yine tutar ve hiçbiri 0,03 basamaktan ya da %2'den çok kötüleşmez; göze çarpan sınır pikseli toplamda en çok 1/4'ü; çevresinden koyu piksel 0; yeni koyu benek silinenin en çok 1/20'si |
| 8 | Gözle | on sekiz kesitin en kötü karesi karşıtlığı artırılarak incelenir |

Öne geçemediği yerde sayı Ekstrapolasyon'la yan yana yazılır.

## 2. Özellikler birlikte

| | Sınanan | Sınır |
|---|---|---|
| 9 | Hale koruyucusu; HUD koruması, titreşim azaltma, titretme, ton ve renk eşleme, eski iki güç ile tek tek ve birlikte (`edge_mix217.py`, WARP) | kapalıyken ve Sade değilken önceki paketle bit bit aynı; açıkken yalnız sınır değişir, parlama, koyu benek ve titreme artışı yok |
| 10 | Aynı ayarlar her karede rastgele değişirken, boyut ve biçim değişimi, ara verme ve sıfırlama ile (WARP) | aygıt hatası yok, geçersiz sayı yok; Sade dışındaki karelerde önceki paketle bit bit aynı |
| 11 | Motor | hale işi motora dokunmadı: `third_party/mochizuki` ve `dlssnr/backend` önceki paketle aynı |

## 3. Hata ve dayanıklılık

| | Sınanan | Sınır |
|---|---|---|
| 12 | Uzun karma koşu, yeni iki tohum: yöntem, Sade sürümü, güç, kesinti, bozuk ve eksik vektör, çözünürlük değişimi | hata, doğrulama uyarısı ve geçersiz sayı yok; bellek büyümez |
| 13 | Kurala sonsuz, geçersiz, eksi, çok büyük değerler | geçerli piksel geçerli kalır (24 Aralık 16:00'da bir açık bulundu ve kapatıldı) |

## 4. Menü, ayar dosyası, yeni özellikler, kurulum

| | Sınanan | Sınır |
|---|---|---|
| 14 | Menü seçenekleri, çeviri, sıfırlama, kaydet ve yükle | seçilen her ayar kaydedilip aynen geri gelir |
| 15 | Eski sürümlerin ayar dosyaları (2.1.16, yayımlanan 2.1.17, önceki test paketleri) | açılır, görünümü değiştiren bir seçenek kendiliğinden açılmaz |
| 16 | OpenFG 0.1.3, OpenSR 0.1.4, eski oyun köprüsü | GitHub'daki açılış, kapanma ve kare sınamaları geçer; NVIDIA dosyası yoksa oyun çökmeden devam eder |
| 17 | Paket: temiz kurulum, yayımlanan 2.1.17'den geçiş ve geri dönüş, onarım, kaldırma; x86 ve x64 | GitHub'daki kurulum sınaması geçer; paketin dosyaları önceki paketten yalnız beklenen yerde ayrılır |

FPS, gecikme ve OpenFG'nin oyundaki görüntüsü burada ölçülemez.
