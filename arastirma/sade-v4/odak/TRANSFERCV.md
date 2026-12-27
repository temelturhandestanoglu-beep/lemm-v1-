# 3,00 · Öğrenilmeyen stil ve konumlarda çapraz denetim

**İlk dört yöntemde aynı mutlak koşullarla 24 stil denemesinin hiçbiri uygun ağırlık üretemedi.** `meet` kullanıldığında 24 denemenin tamamında öğrenim tamamlandı. Dışarıda kalan stilde ise N1 ve N3 birlikte korunamadı. Sekiz seçeneğin hepsi Standard ve Cinematic’te N3 hatasını, Natural’da N1 hatasını artırdı.

## Hangi bölgeler kullanıldı?

[Sabit dokuz JPEG’de](../koruma/pins.json) yalnız faz 0 için ayrılan 96 eğitim bölgesi kullanıldı. 288 değerlendirme bölgesinden örnek alınmadı. Her stilde 8 × 16 düzeninde sıfırdan sayılan satır ve sütun için `(2 × satır + sütun) mod 4 = 0` olan 32 konum var. Öğrenim ve ölçüm için her 120 × 120 hücrenin 108 × 108 merkezi alındı. Yalnız V3’ün komşu hesabı için aynı hücre içinde merkezin bir piksel çevresi de okundu.

- **Stil ayrımı** iki stildeki 64 bölgeyle öğrenip üçüncü stilin 32 bölgesini dışarıda ölçtü. Aynı sahne konumu farklı stillerde görülebiliyor.
- **Konum ayrımı** her konumu `(satır + sütun // 4) mod 4` ile dört gruptan birine atadı. Tam sayı bölmesi kullanıldı. Aynı konum üç stilde de aynı grupta kaldı. Her katta üç stilden 24’er bölgeyle öğrenildi ve 8’er bölgede ölçüldü. Böylece 72 eğitim ve 24 dışarıda ölçüm bölgesi var.

Yöntemler yalnız X, P, Q girişlerini kullanıyor. [Öğrenim yordamı](transportfit.py) değiştirilmedi. Drift, Transport, Axial ve Coupled, iki farklı N1 üst sınırıyla çalıştırıldı. `initial` için 7,46 ve `reserve` için 7,36 kod. Toplam etki X’ten en az 14,03, üçüncü katkı Q’dan en az 1,94 kod uzakta olmalı. Bunlar kullanılan eğitim parçasında, ham ve sınırlanmış hesapta birlikte sınandı. Çözücü yalnız iç güven payını artırabildi. V3 hiçbir katsayının hesabına girmedi.

## İlk geçiş

İlk adımda N1 sınırı altında mümkün olan en yüksek X uzaklığı, stil denemelerinin 20’sinde ve konum denemelerinin 29’unda 14,03 kodun altında kaldı. Bu sınır yalnız ilgili doğrusal hesap ve sabit katkı için geçerli. Dört stil ve iki konum denemesinde çözücü ancak iç güven payını artırdıktan sonra X üst sınırına takıldı. Bu altı başarısızlık ilk eşiklerin matematiksel olarak olanaksız olduğunu göstermiyor. Çözüm bulunamayan denemelerde dışarıda ölçüm boş bırakıldı.

32 konum denemesinin yalnız birinde, 1. grup dışarıdayken Drift ve `initial` ile uygun katsayılar bulundu. Aşağıdaki dört sayı, sınırlama sonrası son RGB çıktısı Y’nin N1, X, Q ve N3’e RMS uzaklığıdır. Birim 8 bit RGB kodu. Geçmiş katkısı ve ek FP16 veya RGB8 yuvarlaması yok.

| Konum grubu 1 · 24 bölge | N1 | X | Q | N3 |
| --- | ---: | ---: | ---: | ---: |
| V3 | 7,39215 | 13,32742 | 1,65295 | 3,84952 |
| Drift · initial | 7,15765 | 12,98125 | 2,68437 | 5,03940 |

## İkinci geçiş · meet

[İkinci geçişte](agreementfit.py) `shapes` işlevinin `meet` ağırlığı kullanıldı. Bu ağırlık karanlıkta iki artışın yön ve büyüklük bakımından uyumuna ve enerjinin düşük olmasına bağlı. Öğrenilen katkının payı bir eksi bu ağırlıktır. Önceki 56 kaydın sayısal içeriği korundu. İki geçişte ayrımlar, V3 ve eşikler aynı.

### Üç stil ayrımı

Sütunlar bütün katlarda öğrenim koşulunu geçen seçenekler için dışarıda kalan 96 bölgenin birlikte hesaplanan RMS uzaklıklarıdır. Son iki sütun V3’e göre N1 ve N3 hatasının yükseldiği katları sayar. Her katın katsayıları ayrıdır.

| Yöntem | N1 | X | Q | N3 | N1 kötü kat | N3 kötü kat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,47343 | 13,95407 | 1,80335 | 3,88520 | 0 | 0 |
| Drift · initial | 7,53126 | 14,10643 | 2,04441 | 3,90638 | 1 | 2 |
| Drift · reserve | 7,46882 | 14,14059 | 2,11235 | 4,07333 | 1 | 2 |
| Transport · initial | 7,53373 | 14,10675 | 2,04873 | 3,95079 | 1 | 2 |
| Transport · reserve | 7,45320 | 14,13011 | 2,15096 | 4,16864 | 1 | 2 |
| Axial · initial | 7,53633 | 14,11184 | 2,04091 | 3,90941 | 1 | 2 |
| Axial · reserve | 7,46249 | 14,13576 | 2,12417 | 4,09983 | 1 | 2 |
| Coupled · initial | 7,53401 | 14,10853 | 2,03984 | 3,91537 | 1 | 2 |
| Coupled · reserve | 7,46459 | 14,13929 | 2,12392 | 4,10321 | 1 | 2 |

### Dört konum ayrımı

Sütunlar bütün katlarda öğrenim koşulunu geçen seçenekler için dışarıda kalan 96 bölgenin birlikte hesaplanan RMS uzaklıklarıdır. Son iki sütun V3’e göre N1 ve N3 hatasının yükseldiği katları sayar. Her katın katsayıları ayrıdır.

| Yöntem | N1 | X | Q | N3 | N1 kötü kat | N3 kötü kat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,47343 | 13,95407 | 1,80335 | 3,88520 | 0 | 0 |
| Drift · initial | 7,68075 | 14,30578 | 2,17665 | 3,94715 | 4 | 2 |
| Transport · initial | 7,67989 | 14,30379 | 2,21943 | 4,01782 | 4 | 2 |
| Axial · initial | 7,68208 | 14,30689 | 2,19573 | 3,96961 | 4 | 2 |
| Coupled · initial | 7,68139 | 14,30706 | 2,19274 | 3,97284 | 4 | 2 |

Konum ayrımında 32 denemenin 28’i uygun katsayı verdi. Dört `reserve` seçeneğinin tamamında 3. grup dışarıda bırakıldığında çözücü artırılmış iç güven payını sağlayamadı. Bu dört seçeneğin ilk üç katına ait ölçüler dosyada duruyor. Eksik kalan 24 bölgeyi dışarıda bırakıp tam ortalama vermedik.

Dört `initial` seçeneğinde de N1 hatası dört katın tamamında arttı. N3 hatası 0 ve 1. gruplarda azalırken 2 ve 3. gruplarda arttı. Örneğin 3. gruptaki Drift N3 hatası 3,94969, V3 ise 3,27942 koddu. Aynı sahnenin bu iç ayrımları başka sahneler veya hareketli görüntüler hakkında sonuç vermiyor.

## Tekrar

[Betik](transfercv.py) hesapları tek CPU çekirdeğinde yürütür. [Kayıtta](evidence/transfercv.json) `style` ve `region` ilk 56 denemeyi, `meet.style` ve `meet.region` ikinci 56 denemeyi içeriyor. `train` ve `test` bu dosyada yalnız ilgili faz 0 katının iç ayrımıdır. `attempts` her çözüm denemesini, `heldout` ise yalnız kabul edilen katsayılarla ölçülen son çıktıyı tutar. Dört uzaklık ve bölge dizileri, `test` konum sırasını izler. `first_hash` ilk geçişteki iki ayrımın ve tüm ölçülerin SHA-256 özetidir.

Odak dizininde ilk komut iki geçişi de üretir, ikincisi eski 56 sonucu koruyup yalnız ikinci geçişi yineler. Son komut JPEG açmadan kaynak özetlerini, kat ayrımlarını ve kayıtlı sonuçları doğrular.

```sh
python3 -B transfercv.py "$DATA"
python3 -B transfercv.py "$DATA" --reuse-first
python3 -B transfercv.py
```
