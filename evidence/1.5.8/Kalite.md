# Lemmylevni 1.5.8 geliştirme adayı ve Apex FG-V.B16

Bu kayıt [adayın kaynak kodunu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b0aaa4bbbcd54c9b15d8a9e9e8314d1a490db63f) ve aynı kaynakla yapılan testleri kapsar. Her düzeltme ait olduğu mevcut işleme otomatik uygulanır. Menüye yeni düğme eklenmedi.

## Düzeltilen davranışlar

| Yol | 1.5.7'de yeniden üretilen sorun | Adayda doğrulama |
|---|---|---|
| ANR'ye kamera verisi gönderen Streamline yolu | Sonsuz uzak düzlemde normal ve ters derinlik geçersiz izdüşüm verebiliyordu | Windows'ta MSVC ve DirectXMath ile 288 başarısız sayısal vaka sıfıra indi. Sonucun 360 vakası geçti. |
| D3D12 kaynak etiketleme | ANR girdisi etiketlendikten sonra komut listesine öncesiyle eşleşmeyen bir durum geçişi yazılabiliyordu | İki hatayı yakalayan 12 akış kontrolünün tümü geçti. |
| Yerleşik XeFG zamanlayıcısı | İş süresi tahminine başka karenin beklemesi karışabiliyordu. Uzun duraklamadan sonraki ilk ölçüm eski örnekleri kullanabiliyordu. | 140 senaryoda 13.860 aralık karşılaştırıldı. Dört sabit rastgele tohumla 320.000 kaynak kare, 984 geçmiş sıfırlama ve 319.016 bağımsız medyan karşılaştırması çalıştı. |
| Son görüntüden üretilen ara karelerin sunumu | Düzenli 100 ms üzeri aralıklar takılma kabul ediliyordu. Yeni oyun karesi geldiğinde eski işçi bazen önceki hedefi bekliyordu. | 5–60 temel FPS ve 2×–6× kapsamındaki 410 zamanlama senaryosu geçti. 20 FPS ve 3× örneğinde yeni kare 2 ms'de geldiğinde işçi önceden 16,67 ms, adayda 2,00 ms bekledi. |
| Ayrı arayüz katmanını çizen D3D12 yolu | Düz ve önceden çarpılmış alfa formüllerinin ters seçilmesi yarı saydam kenarların rengini bozuyordu. | Windows WARP üzerinde hem gömülü shader hem çalışma anında derlenen shader ile 256 alfa seviyesi tarandı. 4.096 renk/alfa kanalı karşılaştırmasında 1 seviye toleransı aşan sonuçlar 2.896'dan sıfıra indi. |

D3D12 arayüz düzeltmesi, oyunun kullanılabilir bir arayüz dokusu verdiği ve mevcut arayüz çizim yolunun çalıştığı durumları kapsar. Yerleşik XeFG zamanlayıcısı ile harici MFG Unlocker farklı sahiplik yollarıdır. Harici aracın iç zamanlayıcısı için bu kazanç ölçülmedi.

## Windows zamanlayıcısıyla öncesi ve sonrası

Aynı Windows Server 2022 koşusunda 1.5.7 ile aday kaynak kodu, gerçek Win32 işçi iş parçacığı ve yüksek çözünürlüklü zamanlayıcıyla çalıştırıldı. Kaynak kare bildirimini hâlâ bekleyen işçinin dönüş süresinin medyanı 1.5.7'de 15,537 ms, adayda 1,024 ms oldu. Yüzde 95 değeri 36,351 ve 1,061 ms ölçüldü. Denenen 72 kesinti koşulunun sırasıyla 21 ve 40'ında yeni kare bildirimi işçinin bekleme aralığına denk geldi. Medyan ve yüzde 95, her sürüm için bildirimin etkin beklemeye denk geldiği kendi örneklerinden hesaplandı. [Aynı makinedeki iki çalıştırmanın günlüğü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43586946575)

## B16 bileşeni ve kameranın önceki kareye dönüşümü

Geliştirme kaynağında B16 için OptiScaler addon arşivi SHA-256 ile sabitlendi. Arşivdeki aygıt kitaplığı, SDR/HDR programları, çekirdekler, ayarlar ve bildirimlerden kurulumun kullandığı 21 dosya doğrulanır. Önceki bileşen kataloğuna kıyasla 18 dosyanın içeriği değişti. Bağımsız kurulum betiği özel bir test dizini hazırlar, B15 kurulum dizisini korur. [Apex Compute sürüm sayfası](https://github.com/apex-compute/ANR/releases/tag/FG-V.B16)

Aday, varsayılan görüntü alanından gelen güvenilir Streamline dönüşüm çiftini ait olduğu kaynak kareyle birlikte taşır. Sahne kesiminde, eksik veya ters olmayan çiftte, başka bir kareye ait veride ve diğer FG girdilerinde önceki davranış kullanılır. Üreticinin B15 görüntü çiftinde hareketi en yüksek yüzde 10'luk bölgede özgün kamera dönüşümleriyle RGB ortalama mutlak hata 0,0501, eksik ve birim matris koşullarında 2,0071 çıktı. Bu karşılaştırma aynı referans karşısındaki model davranışını ölçer. [B15 kamera ve vektör deneyleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43587788008)

### B15 ve B16 karşılaştırması

Tablodaki değerler, üreticinin gerçek ara kare motorundan okunan 1080p görüntülerin sentetik ara an referansına göre RGB kenar hatasıdır. 0–255 ölçeğinde küçük değer daha iyidir. B15 ve B16 için sahne, kamera ve hareket aynıdır.

| Ortak test | B15 | B16 |
|---|---:|---:|
| Sabit sahne | 7,01 | 4,59 |
| Yatayda 24 piksel ilerleyen nesne | 13,54 | 17,66 |
| Yatayda 48 piksel ilerleyen nesne | 16,07 | 16,36 |
| İnce nesne, 3 piksel genişlik | 16,35 | 23,79 |
| Tekrarlayan çizgiler | 16,11 | 11,34 |
| Hareketli duman | 26,63 | 32,34 |

1080p’de kitin kendi raporladığı `host_vs_reference_db` alanı 2× için 83,70 ve 4× için 83,44 dB idi. Bu alan dışarı aktarılan RGB görüntüsünün standart PSNR ölçümünden ayrıdır. Örneğin 2× için dışarı aktarılan RGB'den bağımsız hesaplanan PSNR 39,48 dB oldu. Kitin kabul eşiği ölçüm amacıyla 0'a ayarlandı. Aynı B16 kamera deneyinde hızlı bölgede gerçek dönüşümlerle ortalama mutlak hata 0,0662, eksik matrislerle 2,0452 oldu. Bu değerler model girdilerinin etkisini gösterir. Oyun motorunun sağladığı geçerli önceki-kare kamera bilgisini kullanan yollar bundan yararlanabilir.

Windows, sağlayıcının Authenticode imzasını geçerli ve imzalayanı Apex Compute, Inc. olarak doğruladı. B16 Windows DLL'inde gereksinim sorgusu ve başlatma geçti. Microsoft yazılım aygıtında özellik oluşturma 0xbad00000 sonucu verdi. Piksel karşılaştırmaları Linux taşınabilir B16 test kitinden alındı. [B16 model sonuçları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43588772711) · [Windows imza ve yükleme deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43589003589)

### Beş araç ve yol sahnesi

Her satır araç ile yolun bağımsız hareket ettiği bir 1080p sahnedir. Her iki modele aynı kare çifti verildi. Tam ortadaki görüntü aynı sahne fonksiyonundan hesaplandı. Sayılar 8 bit RGB mutlak hatasıdır. Her hücrede önce B15, ardından B16 ölçümü var.

| Yol / araç hareketi (piksel) | Tampon | Tamponun altındaki yol | Alt şerit | Tüm kare |
|---|---:|---:|---:|---:|
| 8 / 0 | 10,79 → 7,68 | 36,85 → 14,91 | 39,10 → 22,82 | 21,88 → 9,38 |
| 24 / 0 | 12,03 → 10,62 | 33,39 → 31,58 | 34,07 → 24,17 | 15,39 → 14,60 |
| 48 / 0 | 12,27 → 11,79 | 40,01 → 34,27 | 36,16 → 34,54 | 16,56 → 17,77 |
| 24 / 12 | 14,01 → 12,12 | 33,52 → 31,46 | 34,07 → 24,17 | 15,62 → 14,84 |
| 48 / -24 | 20,09 → 18,86 | 40,64 → 33,73 | 36,16 → 34,54 | 17,11 → 18,34 |

B16 üç hedef bölgenin ortalamasını da beş sahnede düşürdü. Yolun 48 piksel ilerlediği iki sahnede tüm kare ortalaması yükseldi. Araç −24 piksel giderken tampon bölgesinde hata eşiğini aşan piksel sayısı da 11.483’ten 11.864’e çıktı. Test bir oyunda kaydedilmiş sürüş içermez. [İki üretici sürümünün çalıştırma kayıtları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43589343190)

### 1440p ve 4K referans tekrarı

2560×1440 ve 3840×2160 çözünürlüklerde, her sürümün kendi yayımlanmış ara kare referansına göre dışarı aktarılan 8 bit RGB değerleri bağımsız olarak karşılaştırıldı. 2× için ortadaki, 4× için üreticinin 0,75 referansına karşılık gelen çıktı ölçüldü. B15 ve B16 kendi model referanslarıyla karşılaştırıldığı için bu tablo oyun içi görüntü kalitesini sıralamaz.

| Çözünürlük | Çarpan | B15 RGB PSNR | B16 RGB PSNR | B16'da en fazla bir ton sapan renk kanalları |
|---|---:|---:|---:|---:|
| 1440p | 2× | 40,64 dB | 40,00 dB | %99,76 |
| 1440p | 4× | 41,88 dB | 40,61 dB | %99,79 |
| 2160p | 2× | 41,01 dB | 40,17 dB | %99,77 |
| 2160p | 4× | 42,64 dB | 40,76 dB | %99,79 |

[1440p ve 4K karşılaştırma kayıtları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43590232805)

## B15 ile yapılan ilk ANR ara kare deneyleri

Sabitlenmiş FG-V.B15 Linux test kiti 1920×1080 RGBA görüntüler üretti. Vulkan llvmpipe yazılım aygıtında, test süreci için aygıt türü seçimi değiştirildi ve tamamlanma zaman aşımı uzatıldı. Donanımın bildirdiği yetenekler ve ağın yaptığı hesaplama korundu. Üreticinin referans çıktısıyla 2× ve 4× karşılaştırmaları 87,41 ve 88,83 dB verdi. Bu değerler üretici çıktısıyla uyumu ölçer.

Kontrollü deneyde iki oyun karesi arasında 24 piksel ilerleyen nesnenin tam orta anı matematiksel olarak biliniyordu. 8 bit RGB hareketli kenar bölgesindeki ortalama mutlak hata doğru hareket verisiyle 13,54, sıfır veriyle 42,80, ters yönle 53,65 oldu. Bunlar üç farklı girdi koşuludur. 240 piksel/saniye sabit hız varsayılırsa 24 ve 48 piksellik adımlar sırasıyla 10 ve 5 temel FPS'ye denk gelir.

İki kaynağın uzlaştığı pikselleri kullanan deneysel filtre 24 piksellik harekette kenar hatasını 13,54'ten 7,39'a indirdi. Ara anda görünen flaşta 275.922 piksel, gömülü nişangâhta 93 piksel ve duman sahnesinde bir piksel referanstan daha uzağa gitti. Flaşlı ve flaşsız hareket sahnelerindeki iki giriş karesi birebir aynıydı. Ağ her ikisi için SHA-256 değeri aynı ara kareyi üretti. B16 ile tekrarlandığında filtre, ortalama flaş hatasını 94,50’den 93,93’e indirdi ancak 218.542 pikseli kötüleştirdi. Ayrıca nişangâh sahnesinde 32 piksel kötüleşti. Bu nedenle filtreyi iki sürümde de etkinleştirmedim.

2× testlerde orta ara karenin çıktısı ölçüldü. 4× ve 6× modlarında farklı faz parametreleriyle dışarı aktarılan görüntülerin her çarpan içinde SHA-256 özeti aynı çıktı. Bu ölçümler yalnızca dışarı aktarılabilen kareyi kapsar. Ayrı dünyayı ve nişangâhlı son görüntüyü girdi alan taşınabilir test kitinin çıktısında son arayüz birleşimi gözlenmedi. D3D12 arayüz düzeltmesi kendi shader'larının gerçek piksel okumasıyla sınandı.

Ek olarak hareket vektörünü yalnızca iki renkli kareden tahmin eden yatay blok eşleştirmeyi sınadım. 24 piksel adımında ileri ve geri kontrolünden geçen 17 ön plan noktası doğruydu, ancak kabul edilen 34 sabit arka plan noktası hareketli kenarın vektörünü aldı. Bu yöntemi otomatik bir düzeltme olarak etkinleştirmedim.

## Derleme, birlikte kurulum ve geriye dönük kontroller

OptiScaler çekirdeğinin 276 C++ derleme birimi yeniden derlendi. Üretilen 35.122.688 baytlık x64 DLL'in SHA-256 özeti `3d053cf1a127116b9b0db97eaed08b3fe0aaa5713ef412d84b5af1e7c3896627`. Çekirdekle aynı kaynak sürümünün 106 derleme, davranış ve hatalı girdiyi reddetme kontrolü geçti. Denemeler arasında kamera için 66 vaka, NR, FSR, XeFG kaynak sahipliği, FG sağlayıcı değiştirme, geri dönüş ve kullanıcı ayarları var. Sonraki kaynak değişiklikleri yalnızca aday çekirdekle B16'yı birlikte kurmaya ve bu işlemi doğrulamaya yönelik iki Python dosyasıdır.

1.5.7 tabanlı yalıtılmış test dizininde aday çekirdek ile B16 aynı gerçek PowerShell kurulumundan geçti. Test hedefleri 32 bit D3D9 yürütülebiliri ve 64 bit Vulkan yürütülebiliridir. Bu örnek dosyalar oyun çalıştırmaz. İki mimaride de B15 temiz kurulum, B16'ya yükseltme, B16'yı yeniden kurma ve B15'e geri dönüş çalıştı. Her adımda kurulu çekirdeğin içeriği, ANR kataloğu ve dosyaları doğrulandı. Elle düzenlenen ANR ayarları üç işlem boyunca korundu.

Orijinal ve aday dizinlerde bildirilen 1.671 dosyanın özeti, 1.672 kritik bütünlük girdisi ve 1.169 çalışma zamanı dosya yolu yeniden kontrol edildi. 1.671 dosyanın 1.648'i birebir aynıdır. Değişenler 18 ANR dosyası, OptiScaler çekirdeği ve dört kurulum/kimlik kaydıdır. Dizin bir geliştirme denemesidir. Dağıtım arşivi oluşturulmadı.

## Doğrulama kapsamı

Linux yazılım Vulkan testinde ANR modeli çalıştı. Windows'ta yazılım D3D12 aygıtı XeFG bağlamı oluşturmayı desteklemedi. RX 9070 XT'de Black Ops II, Kane & Lynch ve Phantom Blade ile oyun içi görüntü ve fiziksel girişten ekrana gecikme henüz ölçülmedi. Tam kare üretiminden bağımsız yapılan sunum beklemesi ölçümü bu gecikmenin yalnızca bir bileşenini gösterir.

[Windows kamera ve XeFG aygıt deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43583089883) · [ANR referans karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43584314849) · [Hareket yönü ve fazlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43584881404) · [11 sahnede filtre karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43585410890) · [Nişangâh girişleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43585812200) · [Windows shader piksel sonuçları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43586507433)
