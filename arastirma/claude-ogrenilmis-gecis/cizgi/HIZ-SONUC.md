# Sade hızı: sonuç

24 Aralık 2026. Amaç: Sade'yi en az ilk paketi kadar hızlı yapmak, görüntü akşamki pakette (`ea986d71`, y1) nasılsa öyle kalsın.

Ölçümler yazılım sürücüsünde yapıldı. **Ekran kartı süresi yok, oyunda denenmedi.**

## Kısa sonuç

- **Görüntü:** ağa giren resim bit bit aynı. Görülmemiş yedi sahnede piksellerin en çok %0,19'u akşamki paketten 2 basamaktan (255'te) çok ayrılıyor. Yeni çizgi ya da blok izi yok.
- **Hız:** akşamki paketin her pikselde yüzü aşkın yer okuyan bölümü 16x16 blok başına bir kez hesaplanıyor; adımlar arasındaki bellek trafiği de azaldı. Hesaba göre ilk Sade paketinin düzeyinde ya da biraz altında.
- **Ekstrapolasyon'a kalan fark kapanmadı.** Oyunda ölçülen ilk fark Cronos'ta 0,49 ms'ydi (1708x960, ilk paket). 1440p için şimdiki tahmin 0,6–1 ms. Sade iki geçişin sonucunu kare kare taşıdığı için bu işin bir bölümü ona özgü.

Hesap iki yoldan yapıldı ve aynı sonucu vermiyor, bu yüzden aralık geniş:

| | Ekstrapolasyon | İlk Sade | Akşamki paket | h29 |
|---|---:|---:|---:|---:|
| World at War, oyunda ölçülen NR süresi | | 12,9 ms | 16,0 ms | ölçülmedi |
| Yazılım sürücüsü, 2560x1440, kare başına | 1,10 s | 2,92 s | 4,98 s | 3,26 s |
| Bellek trafiği (hesap), piksel başına | 55 B | ~185 B | 223 B + dağınık okumalar | ~144 B |

Yazılım sürücüsü işlem yükünü, bellek hesabı veri taşımayı öne çıkarır. İlkine göre h29 ilk Sade'den %12 ağır, ikincisine göre %20 hafif. Doğrusunu oyundaki ölçüm gösterecek.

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

Görüntü aynı kalarak bundan sonra bulunabilen kazançlar hesaba göre 0,1 ms'nin altında. Ayrı bir ek paket çıkarmaya değecek bir şey bulunmadı.

## Kare yeniden kullanım, Ekstrapolasyon ile

Eski oyunlarda FPS'i artırmamasının nedeni: hızlı yöntemler ve Sade bu özelliği bilerek durduruyor. Birlikte çalıştırıldı (gerçek ağın kayıtlı cevapları, iki sahne, 640x384, tek yönlü iki kip). Ağ 20 karede 10 kez çalıştı, yani yük yarıya indi. Görüntü bozuldu: kamera dönerken kaskın eski sınırı duvarda iz olarak geri geldi, namlu parlamasında duvarın rengi kırmızı ve yeşile kaydı. **Pakete alınmadı.**

![Soldan sağa: oyun, Ekstrapolasyon, iki yeniden kullanım kipi](hiz/kare-yeniden-kullanim.jpg)

## Ek sınamalar (h23 ya da h29)

- 900 karelik iki uzun koşu: kesmeler, ani ışık, eksik ve bozuk (sonsuz, sayı olmayan) hareket vektörleri. Ağın girdisi 900/900 karede aynı, fark zamanla büyümüyor, bellek sabit.
- Aynı süreçte çözünürlük değişimi, sekiz tur: ayrı süreçtekiyle bit bit aynı.
- 1280x720, 1728x972, 1920x1080, 2560x1440; uzaktaki küçük figürler; derinlikli ve derinliksiz.
- 131x75: ağın girdisi, piramidin her katı tek sayılı.
- Karenin resminin yerinde kalamadığı yedek yol: ağın girdisi aynı, 16 piksellik blokta görüntü aynı.

Ham sayılar ve denemelerin kaynağı: [hiz/](hiz/). Mochizuki'nin ağırlıkları ve oyun görüntüleri konmadı.
