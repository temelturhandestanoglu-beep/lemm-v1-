# Koyu duvarda titreme azaldı, ışık dönüşünde sorun sürüyor

**Karar**　Sade V3 kullanımda kaldı. Dokuz yeni 3.00 adayından hiçbiri tüm koşulları karşılamadı. Düz koyu duvarda önceki Weave denemesinin fazladan dalgalanmasını giderebildim. Dokulu ve renkli gölgeler ile parlama sonrasındaki ikinci kare hâlâ sorunlu.

**Bir sonraki denemenin temeli Balance.** Bu aday koyu bölgelerde RGB ortalamasını renk farklarından ayrı işliyor. Düz, nötr duvarda düzeltmeyi tamamen kapatıyor. Böylece hem önceden kullanılan sekiz düz duvar koşulunda hem de aynı pikselleri izleyen dört yeni düz duvar koşulunda V3’ün iz, kontrol ve dalgalanma değerlerini aynen korudu. Bu eşitlik duvar ölçümleri için geçerli. Hareket eden karakter de dahil olmak üzere bütün kare aynı kalmadı.

## Aynı yerde, aynı ölçümle

Düz duvar sütunları iki ağda ve dört hareket hızında ilk üç kareye bakıyor. Dokulu duvar ve ışık sütunları aynı pikselleri altı kare izliyor. Sayılar 0–255 ölçeğinde ortalama kanal farkı. Küçük değer daha iyi. Dokulu ve düz testlerin maskeleri farklı.

| Yöntem | Düz iz | Düz dalgalanma | Dokulu iz | Dokuda büyüme | Işık dönüşü |
|---|---:|---:|---:|---:|---:|
| V3 | 0,0965 | 0,0746 | 0,8202 | 0,0803 | 0,6780 |
| Weave | 0,1460 | 0,1168 | 0,6588 | 0,0902 | 0,6329 |
| Split | 0,0924 | 0,0741 | 0,6306 | 0,0926 | 0,6349 |
| Band | 0,0924 | 0,0741 | 0,6335 | 0,0915 | 0,6356 |
| Clip 1 | 0,0924 | 0,0745 | 0,6401 | 0,0859 | 0,6436 |
| Orta iki | 0,0947 | 0,0741 | 0,6365 | 0,0930 | 0,6408 |
| Clip 2 | 0,0924 | 0,0744 | 0,6318 | 0,0909 | 0,6393 |
| LeanFix | 0,0931 | 0,0741 | 0,6251 | 0,0909 | 0,6471 |
| Calm | 0,0965 | 0,0746 | 0,6710 | 0,0869 | 0,6451 |
| Bound | 0,0965 | 0,0746 | 0,6779 | 0,0855 | 0,6525 |
| Balance | 0,0965 | 0,0746 | 0,6438 | 0,0945 | 0,6488 |

Balance, dokulu koyu yüzeyde dört koşulun dördünde ortalama izi azalttı. V3’e göre düşüş %21,5. İki kodu tekrar geçen kanal oranı %0,316’dan %0,092’ye geriledi. Küçük hataları da içeren büyüme ölçüsü ise ortalamada %17,6 yükseldi. Dört koşulun ikisinde artış var. Kademeli renkte dört koşulun tamamında hata V3’ten yüksek kaldı.

Band’da ortalama renk katkısını kısarken dört komşudan gelen ayrıntıyı tuttum. Düz duvarda Weave’e kıyasla iz %36,7, dalgalanma %36,5 azaldı. Sekiz koşulda bu iki ölçü V3’ü aşmadı. Buna karşılık duvarın hiç kapanmayan kısmında üç küçük gerileme var. Hafif renk farkları içeren kademeli duvarda ortalama fark V3’ün 0,2000 değerinden 0,2725’e çıktı. Bu nedenle tek başına Band’ı seçmedim.

## Ani ışık ve hatalı komşu

Ayrı bir parlama testinde Band’ın ilk temiz kare hatası V3’ün 2,953 değerinden 2,399’a indi. İkinci karede 1,247’den 1,279’a çıktı. Bu gerileme sekiz koşulun dördünde görüldü. Yukarıdaki ışık sütunu farklı bir sınamada üç yüzey, dört ışık geçmişi ve iki ağın ortalamasıdır. Band 24 koşulun dördünde V3’ten kötü kaldı. Ortalamada Weave’i de geçmedi.

Balance’ın altı karelik ortalaması V3’ten %4,3 daha iyi, Weave’den %2,5 daha kötü. İlk test ağındaki 12 ışık koşulunun hiçbirinde V3’ü aşmadı. İkinci ağda 12 koşuldan sekizinde hata arttı. En büyük fark koyu yüzey karardığında +0,0371 kod.

Bir sınırlama var. Uzun aydınlıktan karanlığa dönüş ve altıncı kare indeksinde sönen iki karelik parlama farklı girdiler olsa da bütün yöntemlerde altı karelik ortalama, renk ve büyüme sonuçları eşleşti. 24 koşul bağımsız 24 kanıt sayılmamalı. İkinci sonucu bir kez sayınca Balance 18 koşulun altısında geride. Ortalama sıralaması aynı kalıyor. Weave 0,6684, Balance 0,6828 ve V3 0,7145.

Dört komşudan taşınan ikinci katkıyı B diye adlandırıyorum. İki alanda B’ye kasıtlı olarak yanlış renk ekledim. Komşu başına sınır koyan Clip 1, bitişik temiz şeritteki RMS hatasını Weave’in 0,7214 değerinden 0,3530’a düşürdü. V3’te bu şerit sıfır. Clip 1 ayrıca Standard’da önceki hibritin sabit N3 kazancının yalnızca %94’ünü korudu.

## Dokulu koyu duvarda iz ne zaman geri geliyor?

Bir koşuda karakter duvarın önünden geçiyor. Eşinde aynı duvar açık kalıyor. Cisim çekilince her kanalda aynı pikseli altı kare boyunca izliyorum. Bu fark eski rengin iziyle beraber görüntü işlemenin diğer etkilerini de içerebilir. Kenardaki iki piksellik kuşak ölçüme girmiyor.

- **Ortalama hata** farkın altı kare boyunca ne kadar büyük kaldığını gösteriyor.
- **Değişim RMS** bir kareden ötekine değişen hatayı ölçüyor. Hızlı sönen bir iz de bu değeri yükseltebilir.
- **Büyüme** hata sıfıra yaklaşırken sıfır yazar. Hata büyürse artan kısmı, işaret değiştirirse sıfırı geçtikten sonraki kısmı yazar. Sabit kalan büyük iz de bu ölçümde sıfır verebilir.
- **Tekrar 2 kodu aşan oran** önce 2 kodu geçen, daha sonra bu sınırın içine giren ve yine aşan kanal yollarını sayıyor. Sonuç piksel alanı yüzdesi değildir.

Clip 2, dokulu duvarda altı karelik hatayı 0,8202’den 0,6318’e, değişim RMS’ini 0,6493’ten 0,6421’e indirdi. 2 kodu tekrar aşan oran %0,316’dan %0,067’ye düştü. Buna rağmen küçük hatalar da sayılınca büyüme 0,0803’ten 0,0909’a çıktı. İnce titreşim için hiçbir tek sayı yeterli değil.

## Renk ağırlığı ne yapıyor?

Kamera ile ağırlıklı parlaklığı sabit tuttum. Yalnızca rengin hafifçe değiştiği sahnede Calm düzeltmesinin ne kadarının kullanılacağını belirleyen ağırlığı değiştirdim. Aynı hesap dört koşulda tekrarlandı. Hatanın yeniden büyümesi V3’te 0,0523, Calm’da 0,0849, dört komşunun ortalamasından renk seçilince 0,0866 ve ilk ölçümün renk ağırlığı sabit tutulunca 0,0516 oldu. İlk renk deneyi sorunun kaynağını ayırıyor. Uygulamaya ek geçmiş eklemedim.

Düzeltmenin sürekli açık kaldığı karşılaştırma ortalamada 0,0511 verdi. İki ince doku koşulunda V3’ten yüksek kaldı. Rengi sabitlemek veya korumayı tümüyle kaldırmak her durumda işe yaramıyor.

## Sabit kare ve NVIDIA karşılaştırması

[Witcher 3 sabit referansı](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) için dokuz JPEG’in dosya özetleri doğrulandı. N3, NVIDIA DLL’inin üç değerlendirmeli kaydı. N1 tek değerlendirmeli kayıt. 3.00 ayarı ağın her karede üç kez çalıştığı anlamına gelmiyor. Adaylar burada JPEG’deki AMD geçişlerinden kurulan ekran formülleriyle karşılaştırıldı. Oyun içindeki etkinleşme koşulları ayrıca geçerli.

| N3 RMS | Standard | Natural | Cinematic |
|---|---:|---:|---:|
| V3 | 5,113 | 4,218 | 3,402 |
| İlk hibrit | 4,681 | 3,736 | 3,000 |
| Weave | 4,659 | 3,718 | 2,990 |
| Band | 4,669 | 3,716 | 2,990 |
| Calm | 4,610 | 3,695 | 2,957 |
| Balance | 4,626 | 3,697 | 2,974 |

Her stilde 32 bölge ve 373.248 piksel kullanıldı. Aynı sahnenin ayrı 32 bölgesiyle yeniden kontrol ettim. İki grupta ve üç stilde Balance, ilk hibrite göre hem genel N3 hem koyu N3 hem de koyu renk farkını düşürdü. Standard’ın ilk grubunda koyu N3 avantajı yalnızca 0,00086 kod. Bu farkın görülür olduğu söylenemez. Aynı grupta 32 bölgenin 15’inde genel N3 sonucu ilk hibritten kötü. Yatay ayrıntı hatası ve tek değerlendirmeli N1 farkı da arttı. Calm her iki grupta ve üç stilde genel N3’ü iyileştirdi ancak koyu renk hatasını büyüttü.

Katsayıların seçiminde bu sahne kullanıldı. İkinci grup aynı sahneden. Bu bir DLSS 5 eşdeğerlik testi veya NVIDIA modelinin yeniden oluşturulması anlamına gelmiyor. Yeni sahnelerde NVIDIA’nın üç değerlendirmeli hareketli referansı bulunmuyor.

## Oyun dokuları üzerinde hareket

[Beş ek kaydın](https://github.com/GrimsVerk/nr-runtime-research/tree/4999b78c9c47ab0ee1b6763bf5f4dafdb86fbbc5) yalnız işleme öncesi görüntülerini kullandım. Her birinde giriş parlaklığına göre iki bölge seçtim. On bölgede iki vekil işlev ve iki geçiş sırasıyla 6.720 hesap adımı yürüttüm. Kayma ve ışık darbesi kontrollü olarak oluşturuldu. Bunlar oynanış veya gerçek NVIDIA hareket kaydı sayılmaz.

Sabit sahne ve tam piksel kayması kontrolünde fazladan dalgalanma saptanmadı. 3/8 piksel kaymada Balance’ın hata büyümesi 0,1011, V3’ün 0,0982. Hareketli parlama dönüşünde büyüme 0,0870’den 0,0846’ya indi, aynı anda altı karelik RMS 6,595’ten 7,126’ya çıktı. Vekil CPU deneyi gerçek shader’daki eksik komşu desteğini ve duvar onarımını içermiyor.

## Sonraki deney

Renge bağlı ağırlığı her karede yeniden değiştirmek dokulu gölgede yeni bir dalgalanma üretebiliyor. Sonraki karşılaştırmada Balance’ın renk ayrımını sabit tutup yalnızca bu ağırlığın etkisini sınamak daha anlamlı. Ölçümde nötr duvar eşitliği, kademeli renk, hatalı B’nin temiz şeride taşması ve ikinci ağdaki ışık dönüşü ayrı ayrı korunmalı. Adaylardan en iyi sayıları seçip tek bir yöntemin başarısı gibi birleştirmedim.

## İş yükü ve sınırlar

- Yazılımsal Vulkan, 384 × 216. İki farklı test ağıyla üç grup ve altı başarılı iş. Her işte 240 hata enjeksiyonu, 1.056 kamera, 3.600 duvar ve 2.880 eşlenmiş kare çalıştırması var. Toplam 46.656. Aynı sahne tekrarları, denetim ve boş duvar kareleri sayıya dahil.
- CPU tarafında her biri 4.096 adımlık dört kesintisiz akış, 1.584 adımlık renk ve hareket sınaması ve 6.720 adımlık ek doku sınaması var. Aynı adayın tekrarını ek örnek saymadım. Ölçüm hesabını ayrıca 531.441 sayısal diziyle ve kayıt okuyucusunu 15 bozuk veriyle sınadım.
- Derlenmiş SPIR-V’de görüntü okuma, yazma ve bariyer sayıları değişmedi. Optimize edilmiş sürümde sayılan aritmetik işlemler V3’te 10.754, adaylarda 10.823–10.859. Bunlar statik sayımlar. Ek ağ çağrısı, kuyruk değişikliği veya bekleme eklemedim. RX 9070 XT’de FPS, kare süresi ve giriş gecikmesi ölçülmedi.
- 1.00 ve 2.00 için ayrılan testlerde çıkış farkı sıfır. Sekiz V3 dosyasının özeti değişmedi. Araştırma dalındaki geçici test çağrısını kaldırdım. Kurulum ve sürüm yayını yapılmadı.

[Ortalama renk ve ayrıntı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52000267397) · [Komşu sınırları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52000439024) · [Merkez ve renk ayrımı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52000887795)

İlk merkez denemesindeki [derleme hatası](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52000799339) iki yerel değişkenin aynı adı kullanmasından kaynaklandı. O deneme ölçümlere girmedi. Düzeltme sonrasında her iki ağ tekrar çalıştırıldı.
