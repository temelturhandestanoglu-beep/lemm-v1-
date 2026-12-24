# Sade hızı: sonuç

24 Aralık 2026. Amaç: Sade'yi en az ilk paketi kadar hızlı yapmak, görüntü akşamki pakette (`ea986d71`, y1) nasılsa öyle kalsın.

Ölçümler yazılım sürücüsünde yapıldı. **Ekran kartı süresi yok, oyunda denenmedi.**

## Kısa sonuç

- **Görüntü:** ağa giren resim bit bit aynı. Görülmemiş yedi sahnede piksellerin en çok %0,19'u akşamki paketten 2 basamaktan (255'te) çok ayrılıyor. Yeni çizgi ya da blok izi yok.
- **Hız:** akşamki paketin her pikselde yüzü aşkın yer okuyan bölümü 16x16 blok başına bir kez hesaplanıyor; adımlar arasındaki bellek trafiği de azaldı (h29). Son sürümde (h33) bir grup belleği çok daha az kez bekliyor ve aynı değerleri daha az işlemle buluyor. Hesaba göre NR süresi ilk Sade paketinin düzeyinde.
- **Ekstrapolasyon'a kalan fark kapanmadı.** Oyunda ölçülen ilk fark Cronos'ta 0,49 ms'ydi (1708x960, ilk paket). 1440p için şimdiki tahmin 0,5–1 ms. Sade iki geçişin sonucunu kare kare taşıdığı için bu işin bir bölümü ona özgü.

Hesap iki yoldan yapıldı ve aynı sonucu vermiyor, bu yüzden aralık geniş:

| | Ekstrapolasyon | İlk Sade | 23 Aralık paketi | h29 | h33 |
|---|---:|---:|---:|---:|---:|
| World at War, oyunda ölçülen NR süresi | | 12,9 ms | 16,0 ms | ölçülmedi | ölçülmedi |
| Yazılım sürücüsü, 2560x1440, kare başına | 1,10 s | 2,43 s | 4,98 s | 3,26 s | 2,95 s |
| Bellek trafiği (hesap), piksel başına: duran yer / yeni açılan yer | 55 B | 150 / 200 B | 165 / 215 B + dağınık okumalar | 130 / 200 B | 130 / 200 B |

Yazılım sürücüsü hesabı, bellek trafiği veri taşımayı öne çıkarır. Birincisine göre h33 ilk Sade'den %21 ağır, ikincisine göre aynı ya da hafif. Doğrusunu oyundaki ölçüm gösterecek.

**Düzeltme:** bu tabloda ilk Sade önce 2,92 s yazıyordu. Ölçüm, ilk pakette olmayan bir adımı da (23 Aralık paketinin 7. adımı, 0,49 s) sayıyordu.

## Bellek bekleme (h32)

h29'da ekran kartının bir çalışma grubu, bir şey okuyup kullanıyor, sonra yenisini okuyup yine bekliyordu. Grup belleği (32 KB) aynı anda çalışabilen grup sayısını sınırladığı için bu beklemeler başka işle kapanmıyor. h32'de her grup okuyacağı her şeyi baştan birlikte istiyor, sonra hesaba geçiyor. Hesabın kendisi değişmedi: **görüntü ve ağın girdisi h29 ile bit bit aynı** (640x384 HDR derinlikli, 640x384 SDR derinliksiz, 1728x972 gerçek ağ; 2,00 ve 3,00).

AMD'nin açık derleyicisi (ACO, GFX1201), 64'lük dalga başına:

| Adım | Gecikme, h29 | Gecikme, h32 | Ters verim, h29 | Ters verim, h32 |
|---|---:|---:|---:|---:|
| 0 (taşıma, güven, piramit) | 17.624 | 6.164 | 2.518 | 1.268 |
| 1 (ekrana yazılan) | 30.528 | 8.940 | 7.632 | 2.235 |
| 2 (blokların duvarı, 64 piksel başına 1/64'ü) | 237.034 | 126.094 | 47.407 | 25.219 |
| 4 (dolgu) | 4.552 | 4.705 | 814 | 1.071 |

Derleyici döngüleri sabit bir katsayıyla tartar, bu yüzden kazancın bir bölümü yalnız sayımdadır (1. adımda bir döngü kalktı). Süre değil, yön gösterir. Yazılım sürücüsünde h32 h29'dan %3 yavaş (orada bellek beklemesi yok, alınmayan yollar da işlenir), h33 %9 hızlı.

Ayrıca: 2. adım genişliği 1440 ve üstü resimde dört kat fazla grup başlatıyordu, çoğu boş; sonucu hiç kullanılmayan bir yazma ve bir okuma kalktı.

## Daha az hesap (h33) ve ilk paketle karşılaştırma

Önceki tablo bütün yolları sayıyor. Eski bir oyunda (SDR, derinliksiz, 3,00) gerçekten koşan yol ayrıca derlendi: bayraklar sabit, ekranın tamamı yeni açılmış, yani en ağır durum. Değerler 64'lük dalga ve piksel başına, AMD'nin açık derleyicisinden; döngülü 2. adım elle tahmin edildi.

| | İlk paket | h32 | h33 |
|---|---:|---:|---:|
| Resim okuması, piksel başına | ~169 | ~50 | ~50 |
| Hesap işlemi | ~1.400 | ~4.700 | ~3.800 |
| 32 bitlik yavaş çarpma | az | 70 | 0 |

İlk paket çok okuyor, az hesaplıyor; h33 tersi. Ekran kartının okuma ve hesap hızlarıyla ikisi de aynı süreye çıkıyor (1440p'de 0,85 ms dolayı, kodlama ve kopyalar hariç). **Bu yüzden iddia "ilk paketin düzeyinde"dir, daha hızlı olduğu gösterilmedi.** h32 aynı hesapla ondan 0,3 ms kadar ağırdı.

h33'te kısalanlar: duvara bir yerde ve dallanmadan bakılıyor; çizgiler dört işlemciyle okunuyor; piramidin üst katlarını grubun ilk 64 işlemcisi yapıyor, kalanı atlıyor; grup belleği adresleri kısa çarpma ve sabit uzaklıkla bulunuyor. Görüntü ve ağın girdisi h32 ile bit bit aynı.

## Sınavlar

| Sınav | Sürüm | Sonuç |
|---|---|---|
| [Birinci](HIZ-SINAV.md) | h18 | **Kaldı.** Bir resimde blok sınırı oranı 1,17, sınır 1,15 |
| [İkinci](HIZ-SINAV-2.md) | h23 | **Kaldı.** 2560x1440'ın sekizi geçti; 640x384'te beş yeni sahnenin ikisi pikselde %0,60'ı aştı (%1,95'e kadar) |
| [Üçüncü](HIZ-SINAV-3.md) | h29 | **Geçti.** Yedi yeni sahne: ortalama en çok 0,306, 2 basamaktan çok en çok %0,19, 4 basamaktan çok en çok %0,018 |

16 piksellik blokta (genişlik 1440 ve üstü) h29, h23 ile bit bit aynı. Bu yüzden ikinci sınavın 2560x1440 bölümü h29 için de geçerli.

Üç zorunlu ölçü, h29: ortalama kenar izi 2,570 (sınır 2,836), açık duvar izi 0,217 (1,000), kask arkasındaki ton farkı 0,952 (1,351).

## Bulunan iki hata

**1. Blok kenarı.** Hızlı sürümde piksel yalnız kendi bloğunun değerini okuyordu. Koşan figürün düz duvarda açtığı yerde blok kenarı ortalama 0,29, en çok 9,5 basamak sıçrıyordu; akşamki pakette 0,047 ve 4,0. Ortalama fark sınırları bunu göstermedi, 2560x1440 bölümündeki tek oran gösterdi. Şimdi 0,044 ve 1,2. Ürün testinde artık ayrı ölçülüyor, önceki sürümde kırmızı.

**2. Küçük resim.** Genişlik 1440'ın altındayken blok başına en çok 4 parlaklık değeri vardı. Yoğun kontrastta aralık 85 basamağa çıkıyordu. Şimdi 14 değer.

## Kısalan işler

- Ağın girdisi, ham cevabı ve bu karenin ölçümü ayrı resimlerde: bir kopyalama adımı kalktı.
- Dolgu piramidi beş ayrı adım yerine ilk adımın içinde ve tek küçük adımda.
- Karenin resmi sonraki kare için kopyalanmıyor, motor iki resmi değiştiriyor (piksel başına 8 bayt).
- Blok boyu boru hattının sabiti: son adım 6734 komuttan 6129'a indi (AMD'nin açık derleyicisi, GFX1201).

## Denenip alınmayanlar

| Deneme | Neden |
|---|---|
| Halkaları büyük resimde de pikselden okumak (h27) | Son adımın hesaplanan yükü %67 artıyor; gerçek boyda fark zaten %0,11 |
| Yarım duyarlıklı toplama (h24) | AMD derleyicisinde komut azalmadı |
| Blok geçişini daraltmak (h20) | Okuma azalmıyor, görüntü biraz uzaklaşıyor |
| Artımları küçük biçimde saklamak | Ağın girdisi değişir |
| Tamamı güvenilir grupları iki aşamada okumak | En çok 0,06 ms (hesap) |

| 2. ve 1. adımı ekranı şeritlere bölerek sırayla çalıştırmak | Önbellek tutarsa 1440p'de en çok 0,2 ms (hesap), tutmazsa kayıp. Kart üzerinde ölçmeden alınmaz |

## Kare yeniden kullanım, Ekstrapolasyon ile

Eski oyunlarda FPS'i artırmamasının nedeni: hızlı yöntemler ve Sade bu özelliği bilerek durduruyor. Birlikte çalıştırıldı (gerçek ağın kayıtlı cevapları, iki sahne, 640x384, tek yönlü iki kip). Ağ 20 karede 10 kez çalıştı, yani yük yarıya indi. Görüntü bozuldu: kamera dönerken kaskın eski sınırı duvarda iz olarak geri geldi, namlu parlamasında duvarın rengi kırmızı ve yeşile kaydı. **Pakete alınmadı.**

![Soldan sağa: oyun, Ekstrapolasyon, iki yeniden kullanım kipi](hiz/kare-yeniden-kullanim.jpg)

## Ek sınamalar (h23, h29, h32 ve h33)

- 900 karelik iki uzun koşu: kesmeler, ani ışık, eksik ve bozuk (sonsuz, sayı olmayan) hareket vektörleri. Ağın girdisi 900/900 karede aynı, fark zamanla büyümüyor, bellek sabit.
- Aynı süreçte çözünürlük değişimi, sekiz tur: ayrı süreçtekiyle bit bit aynı. Uzun koşular ve bu sınama h32 ile yinelendi, sonuç aynı.
- h32'nin baştan istenen okumalarını ürün testi tek tek okumalarla karşılaştırıyor. Bilerek konan dört yanlış okumanın dördünü de yakaladı. İlk yazılışında ikisini kaçırıyordu, testler sıkılaştırıldı.
- 1280x720, 1728x972, 1920x1080, 2560x1440; uzaktaki küçük figürler; derinlikli ve derinliksiz.
- 131x75: ağın girdisi, piramidin her katı tek sayılı.
- h29, h32 ve h33 birbiriyle 2560x1440, 1920x1080, 3456x1440 ve 1280x720'de de karşılaştırıldı. Tek ayrılık: 1280x720, 3,00'te 19,4 milyon değerden biri 1 basamak (komşu renklerin toplanma sırası).
- Karenin resminin yerinde kalamadığı yedek yol: ağın girdisi aynı, 16 piksellik blokta görüntü aynı.

Ham sayılar ve denemelerin kaynağı: [hiz/](hiz/). Mochizuki'nin ağırlıkları ve oyun görüntüleri konmadı.
