# Hale deneyleri ve ret nedenleri

**Karar KALDI.** Aşağıdaki A, B, C ve D laboratuvar kodlarıdır. Kıyas formüllerinde B her zaman 2.1.22, C temiz hedef, U dış korumaya verilen bozulmuş giriş, K ise ölçülen adaydır. Bu harfler #503 performans deneyinin kollarından bağımsızdır. [Ön kayıt](PROTOKOL.md) · [Ara aşamalar ve model içi deneme](KOKEN.md) · [Her grubun en kötü karesi ve iki oran](groups.csv) · [Tekrar komutları](TEKRAR.md)

## Referansın gerçekten bıraktığı hata

[24 örnek](repro.json) 80×80 SDR, sol 40, sağ 150, x=39 veya 40. Dış filtreye yapay ışık verildi. CPU eşlemesi, ürünün HLSL'i ve özeti doğrulanmış 2.1.22 DLL'indeki Surface ve Apply DXBC'si tekrarlandı. DXBC'yi Vulkan üzerinde çalıştırmak için vkd3d ile dönüştürdük. Derleyiciler arası eşitliği genellemedik.

| Taraf ve bant | 1 px | 2 px | 3 px | 4 px | 5 px |
|---|---:|---:|---:|---:|---:|
| Koyu tarafta 230 | 152 | 152 | 230 | 230 | 230 |
| Koyu tarafta 120 | 120 | 120 | 120 | 120 | 120 |
| Açık tarafta 230 | 184 civarı | 184 civarı | 230 | 230 | 230 |

Aynı iki girdi ve aynı yolda iki bağımsız yürütüm bit eşleşmesi istedi. 97×65 etkin alanda 92317 sınavı için HLSL ve paket arasındaki en büyük mutlak fark SDR8 Surface, SDR10 Surface ve SDR8 Apply için 0, lineer tanı için 0,0000011921 oldu. Her deneme kendi derleyicisindeki 2.1.22 çıktısına bölündü. Gömülü kodun diğer derleyicinin paydasına karışması yasak. İlk üç deneyde 8 ve 10 bit kodlar tam aralıkta örneklenmiş, kayıt FP32. Gerçek paket biçimleri ve FP16 kontrolleri ayrı. **HDR kabulü yapılmadı.** Lineer deney yüksek aralıklı sentetik değer kullanır. PQ transferi veya fiziksel ekran sonucu sayılmaz.

## Bağımsız dış koruma sınavı

[İlk geliştirme](dev/22301-sdr8-Surface.json) ve [kapalı tutulan set](exam/92317-sdr8-Surface.json) bağımsız konum, renk ve eğimlerle üretildi. 640 yapay geometrinin yanında 13×8 zaman, çerçeve kenarı ve doku denemesi, ayrıca 21 temiz kontrol var. 744 pozitif ve 21 temiz karardan **birinin** kalması yeterli. Bütün kanallar, tüm etkin alan, eş ağırlık. Tam geçiş için H ve E üst sınırlarına ek olarak koyu hata, yeni koyu piksel, bant dışı değişim, alfa, RGB hatası, tepe, P95, P99, alan ve yatay yayılım denetlendi. Bu tablodaki kabul sayıları bireysel kareler içindir.

| Yöntem | SDR8 Surface | SDR10 Surface | Lineer Surface | SDR8 Apply | SDR8 Surface'te yeni koyu hatalı kare |
|---|---:|---:|---:|---:|---:|
| A, 7 px karşılıklı örnek | 538 | 544 | 546 | 0 | 19 |
| B, 7 ve 18 px, yön ve süreklilik | 681 | 685 | 682 | 0 | 17 |
| C, 18 px, aynı malzemeden üç örnek ve teğet | 658 | 658 | 654 | 0 | 9 |

[SDR10](exam/92317-sdr10-Surface.json) · [Lineer](exam/92317-linear-Surface.json) · [Apply](exam/92317-sdr8-Apply.json) · [Tüm karelerin ölçümleri](exam/) · [HLSL](../../tests/lab222/side223.hlsli)

B'nin 681 başarısı görüntü kalitesi için yeterli değil. İlk geliştirmede eğik, yumuşak 1 piksel şeritte, kare 133'te, H(B)=0,753782 ve H(K)=11,635965. U'ya göre %23,63 iyileşirken eskiye göre **−%1.443,68**. Küçük ama sıfır olmayan payda saklandı. [Örnek ve fark](dev/22301-sdr8-Surface-B-worst.png). Bağımsız seride B'nin en kötü karesi 728, G(B,K)=G(U,K)=%0. Ekran sınırı aynı malzemeden karşı örnek almayı engelledi. A düz 16 px örneğinde aynı sorunu 112. karede yaşadı. A ayrıca ateş, neon ve yerel ışık kontrolünü değiştirdi.

### C'nin 92317 SDR8 Surface sonuçları

| Grup | Tüm koşulları geçen | En düşük G(B,K) | O karede G(U,K) | En kötü kare |
|---|---:|---:|---:|---:|
| Düz | 128/128 | %96,30 | %97,21 | 71 |
| Eğik | 124/128 | %94,33 | %99,43 | 139 |
| Eğri | 92/128 | %48,35 | %48,35 | 368 |
| Kesikli | 111/128 | %96,30 | %97,21 | 455 |
| Köşe | 123/128 | %90,97 | %91,25 | 629 |
| Hareket ve ek kontroller | 80/104 | %0 | %0 | 720 |

[12 px düz şerit](exam/92317-sdr8-Surface-C-straight.png) için 96. karede H(B)=500,996758, H(K)=D(K)=0. [Kare 720](exam/92317-sdr8-Surface-C-worst.png) doku kontrolü. Dosya adındaki move grubu belirtir, bu örnekte doku sabit. H(B)=H(K)=42,078544. 728'de ekran kenarı da %0. 736'da beyaz hata sıfırlansa da 160 korunmuş piksel değişti, D(K)=3,807498. 764'te [amaçlı yerel ışık](exam/92317-sdr8-Surface-C-light.png) 260 pikselde kayboldu, D(K)=67,60. 21 temiz kontrolden 20'si geçti. Alfa değişimi 0. [Enine profil](exam/92317-sdr8-Surface-C-profile.csv).

![Adayın dokuda bıraktığı ışık, ortak ölçekte fark çizimleri ve luma profili](exam/92317-sdr8-Surface-C-worst.png)

Çizimlerde kırmızı pozitif, mavi negatif fark. C ile K'yı karıştırmamak için sütun başlıklarındaki hedef ve aday ibareleri esas alınır. Apply'ın luma oranı renkli fazlalığın yönünü geri alamıyor. Kaynak SDR dönüşümü temiz C ve U için de yapıldı. C adayında 692/744 kare beyaz azalma eşiğine ulaştı fakat hiçbir kare tüm koşulları sağlamadı. Örneğin ilk karede H(K)=0, D(K)=0,0000014631. Bu küçük sayıyı görünür kontur diye yorumlamıyoruz. Ölçülebilir eksi sapma kuralını da değiştirmiyoruz.

[4.590 ayrıntı satırı](exam/detail.csv.gz) gerçek yeniden çalıştırmada FP32 çıktıları ve önceki CSV'yi doğruladı. Düz sınırda normal doğrultuda 10–90 genişlik, doku enerjisi, renk farkı, satır sürekliliği, yeni açılan alanda önceki renge yaklaşma, ters sapma ve sabit alanda değişim içerir. İdeal sentetik hareketin yeni açılan alanında eski ve üç adayda sıfır iz pikseli vardı. Sadece son filtreye verilen bu dizinin kendi geçmişi yok. Gerçek zamansal davranışın yerine geçmez. [Standart Silver](silver/SILVER3.md) ve [ilk iki görünür kare](silver/silver.csv) ayrı tutuldu. İlk açılan soğuk duvar bölgesinde 2,00 için nesnesiz eşe göre H toplamı 130,15 → 114,53 (B adayı), ikinci görünümde 104,68 → 98,68. B aynı sekiz karede 4.376 kontrol konumunu değiştirdi. Sıcak dizide ilk iki bölgede değişim yok. Çıplak duvar bir yaklaşık kıyastır. Bu sayılardan oyun yüzdesi çıkmaz.

## D ve yardımcı derinlik

[Ek ön kayıt](EK-PROTOKOL.md) · [Kod](../../tests/lab222/depth223.hlsli) · [K1](guide/K1-792319.json) · [K3](guide/K3-792319.json) · [Ham ölçümler](guide/)

Kılavuz deneyi 792319'da yeni konumlar, çevrilmiş eksenler ve kanal dizilişiyle yapıldı. Ölçek taraması ayrı, “içte ekle sonra büyüt” ile “gösterim ızgarasına ekle” birbirinden ayrıldı. Geliştirmede sabit yarıçap 16 px iç şeritte 145×97'de %50, 194×130'da %12,5 verdi. [Eski sonuç](guide/fixed-radius.txt). Yarıçapı yalnız çözünürlük oranına bağlamak seçilmiş 32 tekdüze örneği üç ızgarada da %100'e çıkardı. Bu işlem gerçek FSR veya OpenSR değildir.

Asıl sınavda 745 pozitifin 546'sı geçti. Hem RGB hem yapay kılavuzlu denemede en kötü sonuç %0. 1 px yumuşak şeritte H(B)=H(K)=5,935341. Kılavuzsuz güneş ve bloom kontrolü de bozuldu. Kılavuzla temiz kontroller korundu ama sekiz karede yeni eksi hata oluştu. Yedi geçersiz veya güvenilmez kılavuz reddedildi, ters derinlik eşleşti. Benzer renkli iki farklı yüzeyde kılavuz kararı 975 kanal örneğini etkiledi. Derinlik laboratuvarın sentetik F alfa alanında taşındı, sonuç alfası U'dan geldi. Üretim Surface bu veriyi tüketmiyor.

**Ayırt edilemeyen ikizler.** Aynı F, U ve kılavuz iki farklı amaçla işlendi. Birinde dört piksellik şeridin kaldırılması, diğerinde amaçlı yerel ışığın korunması gerekir. Adaya amaç bilgisi gitmedi. Sonuç bit düzeyinde aynı. D doğal ışığı korudu, yapay ikizde %0 kaldı. Bu karşı örneği çıkarınca da normal geometri sınavı geçmiyor.

K1 ve K3, 63312fbb ile iki kararlılık düzeltmeli 9564f7a ağaçlarından yeniden derlenen izole Surface denemeleridir. Kaynak, derlenmiş shader ve çıktı özetleri raporlarda. Kararlılık kodu bu izole geçişte çağrılmaz. Birlikte çalışan oyun veya ürün K3'ü ölçülmedi. Başarısız adaylar çalışma zamanına, menüye veya varsayılanlara girmedi.
