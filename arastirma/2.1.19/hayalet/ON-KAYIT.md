# Hayalet izi: ön kayıt

Yazıldı: 25 Aralık 2026, sınav sahneleri ağdan geçmeden önce. Sınırlar bir kez uygulanır, sonradan değişmez.

## Neyi ölçüyoruz

Sahneler eşli çizilir: aynı kamera, aynı gren, bir kez figürle bir kez figürsüz. İkisinin farkı, figürün arkasında bıraktığıdır.
Ölçü gösterilen resimden alınır, ağın içinden değil. NR gerçek ağ, 640×384, Cronos yolu (titretme, derinlik, genişletilmiş vektör), güç 2,00 ve 3,00.

- **hayalet:** figürün bir önceki dış çizgisi boyunca, içi ile dışı arasındaki basamak. Çizgi boyunca ortalanır (σ 12 piksel): dokunun rastgele farkı söner, kafanın biçimi kalır. Açıldıktan sonraki 1.-3. kare. `pay` 2 kodu geçen çizginin yüzdesi.
- **titreme:** kamera hareketiyle taşınmış iki kare arasındaki fark (3×3), figürün yakınında (4-40 piksel), uzağında, figürsüz resimde.
- **ayrıntı:** çıktının ince ayrıntısının grensiz sahneninkine oranı, duvarda ve figürün içinde.
- **ton ve etki:** NR'nin duvardaki ortalama farkı ve geniş alandaki etkisinin sapması.

## Aday

Sade'nin ağa verdiği geçmiş adım 0'da, ağın kendi okuma kuralıyla taşınır; ağa hareketsiz bir vektör verilir. Geçmiş her yerde ağın bugün okuyacağı değerin aynısıdır, bir yer dışında: iki karenin derinliği "vektörün gösterdiği yerde daha yakın bir şey duruyordu" diyor ve renkler de uymuyorsa. Orada geçmiş, bu karenin 3×3 yumuşatılmışı ve çevresindeki artışlardır. İkinci geçişin dolgusu da orada önce aynı renkli güvenilir yerlerden gelir.

Derinlik yoksa (eski oyunlar) Sade önceki gibi kalır.

## Sınav: altı görülmemiş sahne

`hayalet_veri.py … h2`: g-kar, g-mermer, g-sponza, g-perde, g-gece, g-duz. Kaynakların hiçbiri bu aday için kullanılmadı.

## Sınırlar (2,00 ve 3,00 ayrı ayrı; karşılaştırma yayımlanan 2.1.18 Sade'si)

1. Hayalet payı: ortalama, Sade'nin yarısından az ve Ekstrapolasyon + 0,2 puandan az.
2. Hiçbir sahnede hayalet artmaz (pay +0,2 puan, ortalama basamak +0,05 kod).
3. Titreme: figürün yakınında ve uzağında ortalama artmaz; figürsüz resimde en çok ×1,01; hiçbir sahnede ×1,03'ü geçmez.
4. İnce ayrıntı, duvarda ve figürde, her sahnede en az ×0,98.
5. Ton: figürden uzakta ortalama fark en çok 0,3 kod, bir sahnede en çok 0,6; figürsüz resimde en çok 0,15.
6. NR'nin etkisi her sahnede en az ×0,97 (0,1 koddan küçük mutlak fark sayılmaz: 255 kodda görünmez).

Bir sınır tutmazsa yazılır, gevşetilmez.

## Ek (25 Aralık, 05.10; aday sınav sahnelerinin hiçbirinden geçmeden önce)

Yalnız dayanaklar (yayımlanan 2.1.18 Sade'si ve Ekstrapolasyon) h2'den geçti ve 1. ile 2. sınırın bu kümede hayaleti ölçmediği görüldü.
İz bırakmayan Ekstrapolasyon'un payı 2,00'de 11,0, 3,00'te 16,2 (Sade 15,5 ve 17,6). Sert dokulu duvarda ölçü, yeni açılan dokunun
henüz oturmamış olmasını görüyor. "Sade'nin yarısı" sınırını (7,8 ve 8,8) da, "hiçbir sahnede artmaz" sınırını da Ekstrapolasyon'un kendisi tutamıyor.

- Hiçbir sınır değişmedi. h2'nin altı sınırı yazıldığı gibi uygulanır, sonucu yazıldığı gibi verilir.
- Hayaletin kendisi için ikinci küme eklendi: h3 (`k-gok`, `k-beton`, `k-kum`, `k-koridor`, `k-pus`, `k-boya`), altı yeni az dokulu sahne.
  Aynı betik, aynı altı sınır. Kümenin geçerli sayılması için, aday çalışmadan: Sade'nin ortalama payı en az 1, Ekstrapolasyon'unki en çok 0,3
  olmalı (iki güçte de). Olmazsa küme kullanılmaz, yenisi çizilir ve bu da yazılır.
- Karar: düzeltme 2.1.19'a ancak h3'ün altı sınırı ve h2'nin 3-6. sınırları tutarsa girer. h2'nin 1. ya da 2. sınırı kalırsa rapora "kaldı" diye girer.
- Aday, sınavdan önce donduruldu: `d933bd29` (`il.comp` `7d02f983ca7ea491…`). Yukarıdaki tarifin 3×3 çekirdeği yerine 5×5 (1-2-3-2-1); renk farkı
  0,07'yi geçen komşunun payı kısılır. Geliştirme sahnelerinde (`h-sis`, `h-ic`, `h-kumas`, `h-duvar`) altı sınır iki güçte de tutuyor.

## Ek 2 (25 Aralık, 05.29; aday hâlâ hiçbir sınav sahnesinden geçmedi)

h3 geçerlilik şartını tutmuyor ve kural gereği hayalet sınavı sayılmıyor. İlk üç sahnesinde yalnız `k-kum` izli (Sade 3,4 / 1,2);
`k-gok` ve `k-beton`'da 2.1.18'in Sade'si de iz bırakmıyor, 3,00'te Ekstrapolasyon'un payı (0,2 / 1,4 / 2,3) sınırın üstünde.
Dayanakların bütün sahnelerde söylediği: iz, kıvrımlı zeminde çıkıyor (`h-kumas` 3,2, `g-perde` 6,2, `k-kum` 3,4); düz zeminde ağ yanlış geçmişi kendisi atıyor.

- Yeni küme h4: altı kıvrımlı zemin (`m-yesil`, `m-mavi`, `m-tugla`, `m-gri`, `m-koyu`, `m-hardal`), farklı renk, kıvrım boyu, figür ve hareket.
  Geçerlilik, aday çalışmadan: iki güçte de Sade'nin ortalama payı en az 1 ve Ekstrapolasyon 1. sınırı kendisi tutuyor (payı Sade'nin yarısından az).
- Karar: düzeltme 2.1.19'a ancak h4'ün altı sınırı ve h2'nin 3-6. sınırları tutarsa girer. Sınırlar aynı.
- Aday h3'ten de geçirilir; sonucu karara girmez, olduğu gibi yazılır.

## Ek 3 (25 Aralık, 06.37): derinlik istemeyen kural

h2'nin 4. ve 6. sınırları tutmadı; h4 de geçersiz çıktı (Sade 0,92 / 1,04, Ekstrapolasyon 0,78 / 2,47). `d933bd29` Sade'ye girmedi.
Sonra ürünün kendisine bakınca daha önemli bir kusur çıktı: Cronos'ta derinlik motora hiç ulaşmıyor (vektörler 2560×1440, kare 1705×960, derinlik R32G8X24).
Düzeltme orada hiçbir şey yapmayacaktı. Laboratuvarın "Cronos yolu" derinliği varsayıyordu; bu varsayım yanlıştı.

- Yeni kural (`1a4c3323`): aynı karenin iki pikseli farklı vektörlerle geçen karenin aynı yerinden geliyorsa biri gizliydi; orada görülene benzeyen görünendi.
  Derinlik kullanmaz. Kapalı gelen seçenek olarak duruyor (`Hayalet izini azalt (test)`); kapalıyken programlar 2.1.18'dekiyle bayt bayt aynı.
- Ölçü: h2'nin altı sahnesi, bu kez hiçbir yönteme derinlik verilmeden. Bu kural o sahnelerin hiçbirinden geçmedi. Aynı betik, aynı altı sınır.
- Seçenek kapalı geldiği için sonuç paketi durdurmaz, olduğu gibi yazılır. 3-6. sınırlar tutarsa ilerideki bir sürümde açık gelmesi önerilebilir, tutmazsa test olarak kalır.

## Ek 4 (25 Aralık, 07.45): eski oyunlar

Yukarıda "derinlik yoksa (eski oyunlar) Sade önceki gibi kalır" yazıyor. Ek 3'ün kuralı derinlik istemediği için bunu bozuyordu: eski oyun yolunda figürün ayrıntısı ×0,93-0,99.
Ölçü ve sebep `SONUC.md`'de. Seçenek yükselticisi olmayan oyunlarda artık çalışmıyor (`26862356`), yani o cümle yeniden doğru. h2'nin sonucu değişmedi; o sahneler titretmeli.

## Ek 5 (25 Aralık, 08.12; aday gerçek ağdan geçmeden önce): soruyu dokuya göre kısmak

Sebep, Mustafa'nın "FPS'i düşürmeyecek" şartı. Kuralın yükü sayıldı (`okuma.py`): soru sert dokulu sahnelerde piksellerin %13-39'unda soruluyor ve piksel başına ortalama 9-27 doku okuması ekliyor. Titretilen ince doku hiçbir zaman tam uymadığı için.

- **Aday:** soru yalnız geçen karede görülen, bu karenin 3×3 parlaklık aralığının onda üçünden fazla sapıyorsa sorulur (`|own-was| > max(0.09, 2.7 * aralık)`). Başka hiçbir şey değişmez.
- **Öykünme (`doku.py`, ağ yok):** sorulan piksel `g-kar` %39 → 5, `g-sponza` 21 → 5, `g-mermer` 17 → 6, `g-gece` 15 → 6, `h-sis` 8 → 4. Gerçekten açılan yerin sorulan payı düz ve kıvrımlı zeminde %100, sert dokuda %93-99.
- **Ölçü:** h1'in dört sahnesi, h2'nin altı sahnesi (artık görülmemiş değiller, bu bir sınav değil, gerileme denetimi), üç zorunlu Sade sınırı, `ghost219`. Hepsi derinliksiz, 2,00 ve 3,00.
- **Alınma şartı:** `ghost219` değişmeyen sınırlarla geçer; üç zorunlu sınır tutar; bugünkü seçeneğin tuttuğu hiçbir sınır bozulmaz; `h-kumas` ve `g-perde`'de iz bugünkü seçenekten en çok 0,3 puan fazla olur. Biri tutmazsa seçenek `2ea14203`'teki hâliyle kalır.

**Sonuç (08.36):** alınmadı. `ghost219` ve üç zorunlu sınır tuttu; `g-perde` 3,00'te +0,32 puan, `g-duz`'de iki sınır bozuldu. Ayrıntı `SONUC.md`'de.

## Ek 6 (25 Aralık, 14.05; aday aşağıdaki görülmemiş sahnelerin hiçbirinden geçmeden önce): iz hiçbir yerde yükselmeyecek

İstek (11.47): "Hayalet izinin bazı yerlerde yükselmesini beğenmedim, ya düzelt yada bu haliyle teslim etme." Söz (11.50 ve 12.25): hiçbir sahnede yükseltmeyen
bir hâli bulunmazsa seçenek 2.1.19'dan bütünüyle çıkar.

**Neden yükseliyordu.** Seçenek, yeni açılan yerde ağa geçmiş olarak bir tahmin veriyor: NR'nin orada yapacağı değişiklik çevreden alınıyor. Çevrede NR tek bir şey
yapıyorsa (düz duvar, kumaş) tahmin doğru. Yapmıyorsa (mozaik, güneş vuran şerit, tuğla) yanlış, ve yanlış tahmin yayımlanan Sade'nin bıraktığından büyük bir basamak
bırakıyor. İkinci sebep: "yerinde duran" görüntüyü geçmiş sayan kural, mermerde açılan piksellerin %46'sına başka bir taşın görüntüsünü koyuyordu.

**Aday** (`il.comp` `5d642f24d05a84a8…`, laboratuvarda `k3`):

- Adım 0 yayımlanan geçmişi olduğu gibi yazar, değişikliği yalnız alfada bekletir. Açılan dört pikselden biri çevresine bakar: geçen karenin artışları, aynı yüzeyde 24 yer.
  NR'nin orada yaptığı değişikliğin ayrışması 2 kodun altındaysa "denk", 3'ün üstündeyse değil.
- Adım 6 denk olanların payını 128×128'lik bölgelerde toplar. Adım 4, çevredeki bölgelerin payı %55'i geçtikçe açar, %70'te tam açıktır. Altında geçmiş, yayımlanan Sade'ninkidir.
- Gizleyen ile gizlenen 10 koddan az ayrılıyorsa hiç sorulmaz (kartın yükü): sert dokulu sahnelerde sorulan piksel %20-29'dan %7-8'e iner.
- `ghost219` değişmeyen sınırlarla (2 ve 1,5 kod) geçiyor: en zor yer 1,93, uzakta 1,24.

**Ölçünün kendi dağılımı.** Yayımlanan program iki kez, ikincisinde her dizinin ilk karesinde tek pikselin tek kanalı bir kod farklı: pay `g-perde` 9,9 → 17,6,
`g-mermer` 37,0 → 35,8, `g-sponza` 19,1 → 18,3, `g-gece` 18,0 → 17,5. Ağ girdideki en küçük farkı bütün resme yayıyor. Sınır 2'nin payı (+0,2) bu dağılımın çok altında;
sınır **gevşetilmiyor**, onun yerine şu iki kural koşudan önce yazılıyor:

1. **"Kapalı" sahne.** Bir sahnenin figürlü ve figürsüz bütün kareleri iki güçte de, aynı programın eşiği hiç geçmeyen hâliyle (`k3k`) bit bit aynıysa seçenek orada hiçbir şey
   yapmamıştır. O sahnenin ölçüsü yayımlananınkidir ve iz yükselmemiştir.
2. **Açılan sahne.** Aday ve kapalı hâli ikişer kez koşar (ikincisi tek kodu oynatılmış girdiyle); karşılaştırma iki koşunun ortalamasıyladır. Sınır aynı: pay en çok +0,2 puan,
   basamak en çok +0,05 kod.

**Sahneler**, derinliksiz, 2,00 ve 3,00, 12 kare:

- **h5**, altı oyun resmi: `r-witcher`, `r-orman`, `r-kemer`, `r-uzay`, `r-mezar`, `r-lamba`. Hiçbir hayalet kümesinde kullanılmadı, hiçbir yöntem bunlardan geçmedi.
- **h4**, altı kıvrımlı zemin. Bu kural o sahnelerden geçmedi (yayımlanan Sade ve Ekstrapolasyon geçti).
- **h2**, itiraz edilen tablo. Artık görülmüş sahneler: sınav değil, gerileme denetimi. Yayımlananın eski ölçüsüyle de karşılaştırılır.

**Şartlar.** Biri tutmazsa seçenek 2.1.19'dan bütünüyle çıkar (menü, INI anahtarı, motor, program, sınama), araştırma kaydı kalır. Bu kümelerle ikinci bir deneme yapılmaz.

1. Sınır 2, üç kümenin her sahnesinde, iki güçte.
2. `g-perde` ve `h-kumas`'ta pay yayımlananın en çok yarısı.
3. Sınır 3'ün sahne ölçüsü (×1,03), sınır 4 ve sınır 5, üç kümede.
4. Üç zorunlu Sade sınırı, seçenek açıkken: 2,836 / 1,000 / 1,351.
5. `ghost219` değişmeyen sınırlarla.

Sınır 1, sınır 3'ün ortalama ölçüsü ve sınır 6 olduğu gibi yazılır, karara girmez (Ek 3'teki gibi: tutmazsa seçenek test olarak kalır, açık gelmesi önerilmez).

**Sonuç (15.24): kaldı.** Şart 1, 2, 3 ve 5 tuttu (18 sahnenin hiçbirinde iz yükselmedi). Şart 4 tutmadı: seçenek açıkken kaskın arkasındaki ton 3,25 kod, sınır 1,351
(yayımlanan 0,58, bir önceki seçenek 1,25). `k3` 2.1.19'a girmez. İkinci koşular yarıda kesildi, sonuçları yok.

## Ek 7 (25 Aralık, 15.46; yeni aday h6'nın hiçbir sahnesinden geçmeden önce): ya hep ya hiç

**Sebep**, yalnız `kask-karsi` sahnesinde arandı (`ton_kk.py`): yarım açılmak. Pay %55-70 arasındayken ağa yarısı figürün, yarısı tahmin olan bir geçmiş gidiyordu. Resme
güvenilecek kadar benzediği için ağ onu alıyor ve figürün tonu kalıyor. Hep açık program 1,24, tek eşikli program 1,14 veriyor. İkinci sebep renk kısayolu: 10 koddan az ayrılan
piksel sorulmayınca orada figürün geçmişi kalıyor (tek eşikle birlikte 1,38).

**Aday** `k9` = `b6de8325` (`il.comp` `5619263a91b6d600…`): bir yer ya bütünüyle açılır (pay > %55) ya da yayımlanan geçmiş bit bit kalır. Renk kısayolu yok, yani sorulan piksel sabahki seçenekteki kadar.

- **Yeni küme h6** (bu aday ve hiçbir yöntem bu sahnelerden geçmedi): `t-gemi`, `t-isin`, `t-savas` (yeni oyun resimleri), `t-pus` (parlak figür, 30 piksele çıkan dönüş, puslu duvar: tonun bozulduğu tür),
  `t-ortu` (kıvrımlı örtü), `t-boya` (düz boya). h2, h4 ve h5 artık görülmüş kümeler: gerileme denetimi.
- **Şartlar Ek 6'nınkiler**, h6 eklenerek: sınır 2 dört kümenin her sahnesinde; `g-perde`'de pay en çok yarı; sınır 3'ün sahne ölçüsü, 4 ve 5; üç zorunlu sınır; `ghost219`.
- Bu kez ikinci koşu yok: açılan sahne tek koşuyla, yazıldığı gibi puanlanır. Dayanak kapalı program (h2'de yayımlananın kendisi).
- Biri tutmazsa seçenek 2.1.19'dan çıkar.

**Sonuç (16.36): kaldı.** İki şart tutmadı: sınır 2 `r-lamba`'da 2,00'de (pay 1,145 → 1,742, izin +0,2) ve sınır 4 `g-duz`'da 3,00'te (duvarın ince ayrıntısı ×0,978, sınır 0,98).
Öbür şartlar tuttu. Kural gereği seçenek çıkacaktı; Mustafa 16.39'da paketi bu hâliyle istedi, 16.44'te düzeltmeyi ChatGPT'nin denemesini söyledi. Ana sürümde ya yeni bir sınavı geçmiş hâliyle bulunur ya hiç bulunmaz.
Sınavdan sonraki teşhis (iki sahnenin ikişer koşusu daha) SONUC.md'de. Bu sonucu değiştirmez.
