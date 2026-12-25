# Sade'nin hayalet izi (Cronos)

25 Aralık 2026. **Durum: KALDI.** `Hayalet izini azalt (test)` 2.1.19'un test paketinde (`b6de8325`, koşu 51786668369) kapalı gelen bir seçenek. Dördüncü ve son hâli, önceden yazılan sınavda iki sınırı tutmadı ([aşağıda](#sınav-ek-7-24-sahne)). Sonradan bakınca iki kalış da ölçünün kendi oynaması içinde çıktı ([teşhis](#sınavdan-sonra-iki-kalışın-sebebi)); bu, sonucu değiştirmiyor, yeni bir sınav gerekiyor. Mustafa paketi bu hâliyle istedi (16.39) ve düzeltmeyi ChatGPT'nin denemesini söyledi (16.44): [iş emri](GPT-IS-EMRI-2.md). Düzelirse kalır, düzelmezse [hazır yamayla](secenegi-sok.patch) çıkar.

Kapalıyken Sade'nin programları yayımlanan 2.1.18'dekiyle bayt bayt aynı. Oyunda ve RX 9070 XT'de denenmedi.

Dört hâl denendi. İlki açılan yeri oyunun derinliğinden buluyordu; görülmemiş sahnelerdeki sınavda kaldı ve Cronos'ta zaten çalışmayacaktı. İkincisi derinlik istemiyor, ama sert dokuda izi artırıyordu. Üçüncüsü ve dördüncüsü yalnız NR'nin çevrede tek bir şey yaptığı yerde açılıyor.

Mustafa'nın gördüğü: karakterin kafasının çevresinde, arkasından açılan yerde kafa biçimli iz. Sade'de var; Ekstrapolasyon'da ve Gerçek geçişlerde yok. Laboratuvar gerçek NR ağıdır, 640×384, yazılımsal Vulkan.

## Sebep

Sade ağa taklit bir geçmiş veriyor: önceki karenin resmi + taşınan artışlar. Yeni açılan duvarda vektör, figürün önceki karede durduğu yere gider.

- Ağ o koyu kafayı cevabına bir miktar geçiriyor: aynı girdiyle en koyu yerde −9 kod, Ekstrapolasyon'da −2,8.
- Bir sonraki karede ikinci geçişin girdisi, açılan yeri piramit dolgusuyla dolduruyor. Dolgunun yarısı figürün kendi payı: bu kez açık bir kafa biçimi.
- Ekstrapolasyon ve Gerçek geçişlerde geçmiş ağın kendi çıktısı olduğu için iz kalmıyor.

`h-kumas` sahnesi izi yeniden üretir: eski dış çizginin 2 kodu geçen payı Sade'de %3,2, Ekstrapolasyon'da 0.

## Çözüm (seçenek açıkken)

Bu tarif ikinci hâlinki. Son hâl aynı geçmişi yalnız çevre denkse koyuyor, başka yerde yayımlanan Sade'nin geçmişini bit bit bırakıyor.

1. Geçmiş adım 0'da, ağın kendi okuma kuralıyla (beş noktalı Catmull-Rom) taşınır. Ağa 1×1 hareketsiz vektör verilir. Böylece geçmiş yalnız istenen pikselde değiştirilebilir; başka her yerde ağın bugün okuyacağı değerin aynısıdır.
2. **Orası geçen karede örtülü müydü?** Bu karenin iki pikseli farklı vektörlerle geçen karenin aynı yerinden geliyorsa biri o sırada gizliydi. Orada görülene hangisi benziyorsa görünen odur. Öteki pikselin vektörü önce o yerin kendisinde, sonra çevredeki halkalarda (3, 7,5, 19, 47, 117, 293 piksel; sekiz yön) aranır. Yalnız renklerin uymadığı pikselde sorulur: geliştirme sahnelerinde piksellerin %3-7'si, sert dokuda %13-39'u.
3. Öyleyse geçmişe bu karenin 5×5 yumuşatılmışı ve çevresindeki artışlar konur. Figürün kenar rengi yumuşatmaya her kontrastta en çok birkaç kod girer.
4. İkinci geçişin dolgusu da orada önce aynı renkli güvenilir yerlerden gelir.

Bütün vektörler bu karenin olduğu için hızlanan kamera sonucu değiştirmez. Ortak hesap, Gerçek geçişler ve Ekstrapolasyon değişmez.

## İlk kural: iki karenin derinliği (`d933bd29`), bırakıldı

- Aşağıdaki sınavda dört sınırı tutmadı.
- Mustafa'nın günlüklerinde Cronos'un derinliği motora hiç ulaşmıyor: kare 1708×960'lık alanın 1705×960'ı, vektörler 2560×1440, derinlik `R32G8X24_TYPELESS`. Çalışma zamanı kılavuz derinliği yalnız kareyle aynı boyda vektörle ve `R32_FLOAT` biçiminde alıyor (Black Flag böyle), ana taraf da yalnız 2,00'nin üstünde veriyor. Laboratuvarın "Cronos yolu" derinliği varsayıyordu. Bu varsayım yanlıştı ve önceki Cronos sınavlarında 3,00'teki kazanç korumasını da oyundakinden iyi göstermiş olabilir.

## Geçmiş neden yumuşatılıyor

Açılan yere karenin kendisi grenine kadar aynı konunca ağ, geçmişe **her yerde** güveniyor ve yandaki figürü kendi (titretme yüzünden kaymış) geçmişiyle karıştırıyor. Figürün geçmişi bit bit aynıyken ince ayrıntısı düşüyor. Tek ağ çağrısı, `h-sis`:

| Açılan yerdeki geçmiş | Figürün ayrıntısı, kare 2 | kare 8 | Açılan yere sızan pay − duvar, kare 8 |
|---|---:|---:|---:|
| 2.1.18 (figürün kendisi) | 0,90 | 0,94 | −0,8 kod |
| Karenin aynısı + artış | 0,85 | 0,79 | −0,1 |
| Yalnız kare | 0,81 | 0,71 | +0,8 |
| 3×3 yumuşak kare + artış | 0,92 | 0,93 | −0,3 |
| 5×5 yumuşak kare + artış | 0,91 | 0,97 | −0,4 |
| Karenin aynısı + 2 kod gren | 0,89 | 0,89 | −0,2 |

Ağın kendi eski çıktısı da grensizdir; yumuşak kare ona benziyor.

### Hangi çekirdek

Çekirdek figürün kenarını da yumuşatırsa ağ geçmişe daha az güveniyor ve figür keskin kalıyor; ama kenarın rengi duvara bulaşıyor. İki ölçü
birbirini çekiyor: `h-sis`'te figürün ayrıntısı (gerçek ağ, 12 kare, 2.1.18'e oran, sınır 0,98) ve `ghost219`'daki en zor yer (yerine geçen ağ, sınır 2 kod).

| Çekirdek | Figürün ayrıntısı 2,00 / 3,00 | `ghost219` en zor |
|---|---:|---:|
| 3×3, yalnız duvar rengi | 0,978 / 0,975 | 1,93 |
| 3×3, düz | 0,991 / 0,990 | 2,60, **kaldı** |
| 3×3, pay 0,10'da kısılıyor | 0,983 / 0,981 | 1,93 |
| 5×5 (1-4-6-4-1), 0,10 | 0,977 / 0,974 | bakılmadı |
| 5×5 (1-2-3-2-1), 0,10 | 0,988 / 0,988 | 2,05, **kaldı** |
| **5×5 (1-2-3-2-1), 0,07** | **0,985 / 0,985** | **1,93** |

Tek sahnenin ölçüsü ±0,005 oynuyor. `ghost219`'un sınırı değişmedi. Bu tablo ilk kuralla ölçüldü. İkinci kuralda aynı çekirdekle figürün ayrıntısı geliştirme sahnelerinde en az 0,989 (aşağıda).

## İlk kuralın sınavı

Aday `d933bd29`, sınırlar ve sahneler ondan önce yazıldı (`ON-KAYIT.md`, ilk hâli `809d6c8b`, ikinci eki `c9468621`). Birinci küme h2, altı görülmemiş sahne, bir kez puanlandı.

| Sınır | 2,00 | 3,00 |
|---|---|---|
| 1. Hayalet payı en çok Sade'nin yarısı ve Ekstrapolasyon + 0,2 | **kaldı**: 14,8 (Sade 15,5, Ekstrapolasyon 11,0) | **kaldı**: 16,8 (17,6 ve 16,2) |
| 2. Hiçbir sahnede artmaz | **kaldı**: `g-mermer`, `g-sponza` | **kaldı**: `g-kar`, `g-mermer`, `g-sponza` |
| 3. Titreme | geçti: figürün yakınında 4,47 (4,61) | geçti: 4,48 (4,64) |
| 4. İnce ayrıntı her sahnede ×0,98 | **kaldı**: `g-duz` duvarı 0,977 | **kaldı**: `g-duz` duvarı 0,967 |
| 5. Ton | geçti | geçti |
| 6. NR'nin etkisi ×0,97 | **kaldı**: `g-perde` 0,909 | **kaldı**: `g-perde` 0,914 |

Ne anlatıyor:

- İzin kendisi `g-perde`'de görülüyor (kıvrımlı kumaş, Ekstrapolasyon'da yok): 6,2'den 1,2'ye, 3,00'te 6,3'ten 1,8'e indi. Aynı sahnede figürün yakınındaki titreme de %27 azaldı.
- 1. ve 2. sınırı sert dokulu sahnelerde iz bırakmayan Ekstrapolasyon da tutamıyor (sınavdan önce yazıldı). Yine de `g-mermer`'de basamağın 1,9'dan 2,5'e çıkması gerçek bir yan etki:
  yeni açılan yere çevreden taşınan artış, dokusu çok değişen duvarda yerin kendi artışı değil.
- `g-duz` neredeyse dokusuz bir duvar. Orada 2.1.18'in Sade'si de iz bırakmıyor, düzeltme yalnız ince dokuyu biraz yumuşatıyor.
- `g-perde`'deki etki kaybı en azından kısmen izin kendisi: ölçü duvarın her yerini sayıyor, kalan iz de NR etkisi sayılıyor. Ekstrapolasyon'un oranı 0,873. Sınır buna göre yumuşatılmadı, kaldı sayıldı.

İkinci küme h3 geçersiz çıktı: Sade'nin ortalama payı 0,73 / 0,35 (en az 1 olmalıydı). Düz zeminlerde 2.1.18 iz bırakmıyor.

## İkinci kural: derinliksiz (`1a4c3323`)

### Geliştirme sahneleri (hiçbir yönteme derinlik verilmeden, yayımlanan Sade → seçenek)

| Sahne, güç | Hayalet payı, % | Figürün ayrıntısı | Duvarın ayrıntısı | Figürün yakınında titreme | Tutmayan sınır |
|---|---:|---:|---:|---:|---|
| `h-kumas` 2,00 | 3,16 → 0 | ×0,999 | ×0,996 | ×0,86 | |
| `h-kumas` 3,00 | 2,87 → 0 | ×0,998 | ×0,995 | ×0,89 | |
| `h-duvar` 2,00 | 0 → 0 | ×0,999 | ×0,996 | ×1,01 | |
| `h-duvar` 3,00 | 0 → 0 | ×0,999 | ×0,996 | ×1,01 | |
| `h-sis` 2,00 | 0,33 → 0 | ×0,990 | ×0,983 | ×0,97 | |
| `h-sis` 3,00 | 1,49 → 0,35 | ×0,989 | **×0,974** | ×0,97 | duvarın ayrıntısı (0,98) |
| `h-ic` 2,00 | 0 → 0 | ×0,998 | ×1,000 | ×1,00 | |
| `h-ic` 3,00 | 0 → 0 | ×0,998 | ×1,000 | ×1,00 | |

`1a4c3323`'ün kayıt metnindeki "figürün ayrıntısı en az 0,998, duvarınki en az 0,995" yalnız `h-kumas` ve `h-duvar` içindir; `h-sis` daha düşük.

- Kural açılan yerin hepsini buluyor; yanlış alarm figürün içinde %0,02-0,2, duvarda yok.
- `ghost219` (yerine geçen ağ, sınırlar aynı): en zor yer 1,93 kod, uzakta en çok 1,24; 2.1.18'in motoru 45 koda çıkıyor.
- Hiçbir şeyin açılmadığı resimde 2.1.18'den en çok 1 kod farklı.
- **Yükü (hesap, `okuma.py`; kartta ölçülmedi):** kural geliştirme sahnelerinde piksellerin %3-7'sinde soruluyor ve piksel başına ortalama 3-4,5 doku okuması ekliyor. Sert dokulu dört sahnede %13-39 ve 9-27 okuma; tek pikselde en çok 480. NR süresinin ne kadar uzadığı ancak oyunda görülür (ölçüldü: **+1,1 ms**, bu dosyanın sonunda).

### h2'nin altı sahnesi, derinliksiz (Ek 3)

Sınırlar ve kural koşudan önce yazıldı, bir kez puanlandı (06.41-07.03).

| Sınır | 2,00 | 3,00 |
|---|---|---|
| 1. Hayalet payı en çok Sade'nin yarısı ve Ekstrapolasyon + 0,2 | **kaldı**: 14,4 (Sade 15,5, Ekstrapolasyon 11,0) | **kaldı**: 16,0 (17,4 ve 16,2) |
| 2. Hiçbir sahnede artmaz | **kaldı**: `g-mermer`, `g-sponza` | **kaldı**: `g-mermer`, `g-sponza` |
| 3. Titreme | **kaldı**: figürden uzakta ×1,0003 (sınır 1), yakınında ×0,973 | **kaldı**: ×1,0001, yakınında ×0,971 |
| 4. İnce ayrıntı her sahnede ×0,98 | geçti (en az 0,985) | geçti (en az 0,981) |
| 5. Ton | geçti (en çok 0,20 kod) | geçti (en çok 0,26) |
| 6. NR'nin etkisi ×0,97 | **kaldı**: `g-perde` 0,908 | **kaldı**: `g-perde` 0,913, `g-duz` 0,906 |

Sahne sahne, eski dış çizginin 2 kodu geçen payı (%), yayımlanan Sade → seçenek:

| Sahne | 2,00 | 3,00 |
|---|---:|---:|
| `g-perde` (kıvrımlı kumaş) | 6,2 → 1,8 | 7,2 → 2,0 |
| `g-gece` | 11,7 → 7,7 | 13,9 → 9,9 |
| `g-kar` | 19,9 → 17,9 | 22,5 → 20,1 |
| `g-duz` | 0 → 0 | 0 → 0 |
| `g-sponza` | 22,6 → **24,6** | 26,0 → **26,3** |
| `g-mermer` | 32,7 → **34,7** | 34,6 → **37,6** |

- Ekstrapolasyon satırı ilk sınavdaki derinlikli koşudan.
- İlk kuralın kaldığı 4. sınır (ince ayrıntı) bu kez tutuyor.
- `g-perde`'de figürün yakınındaki titreme %27 azaldı; ilk kuraldaki kazancın aynısı, derinlik olmadan.
- Sert dokulu iki sahnede pay artıyor. Nedeni ilk kuraldakiyle aynı: çevreden taşınan artış, yerin kendi artışı değil.
- **Karar (Ek 3'te önceden yazıldı):** 3. ve 6. sınır tutmadığı için seçenek açık gelmez, test olarak kalır.

### Üç zorunlu Sade sınırı, seçenek açıkken (3,00)

Üçüncü sınavın on sahnesi, derinliksiz, aynı ölçü.

| Sınır | Yayımlanan Sade | Seçenek |
|---|---:|---:|
| Ortalama kenar izi, en çok 2,836 | 2,123 | 2,089 geçti |
| Açık duvar izi, en çok 1,000 | 0,156 | 0,125 geçti |
| Kaskın arkasındaki ton farkı, en çok 1,351 | 0,583 | **1,252** geçti, ama payı azaldı |

Bedeli aynı sette görünüyor: iki gerçek geçişe göre ton farkı 4,85 → 5,38, toplam fark 7,63 → 8,05, titreme 1,07 → 1,16. Yeni açılan yer artık figürün izini taşımıyor, ama iki gerçek geçişin vereceği tona da biraz daha uzak.

### Eski oyun yolu, seçenek açıkken

Ek 3'ten sonra ölçüldü: derinlik isteyen ilk kural eski oyunlarda kendiliğinden susuyordu, bu kural orada da çalışıyor. 3,00, titretme ve derinlik yok, yayımlanan Sade → seçenek:

| Sahne | Hayalet payı, % | Figürün ayrıntısı | Duvarın ayrıntısı |
|---|---:|---:|---:|
| `h-sis` | 1,05 → 0 | **×0,971** | ×0,983 |
| `h-ic` | 0,26 → 0 | ×0,993 | ×0,993 |
| `h-kumas` | 0 → 0 | **×0,964** | ×0,981 |
| `h-duvar` | 0 → 0 | **×0,932** | ×0,979 |

Orada alacak iz neredeyse yok, figürün ince ayrıntısı ise azalıyor. Sebebi ayırmak için iki yol daha koşuldu (`h-kumas` / `h-duvar`):

| Yol | Figürün ayrıntısı |
|---|---:|
| 8 bit, titretmeli (Black Flag'in yolu) | ×1,001 / ×1,004 |
| fp16, titretmeli (Cronos'un yolu) | ×0,998 / ×0,999 |
| 8 bit, titretmesiz (eski oyunlar) | ×0,964 / ×0,932 |
| fp16, titretmesiz | ×0,962 / ×0,973 |

Sebep titretme: kare pikselin bir parçası kadar kaydırılmıyorsa ağ geçmişe daha çok güveniyor ve figürü yumuşatıyor. **Karar (`26862356`):** seçenek yalnız oyunun yükselticisine çizilen karelerde çalışır. Yükseltmesiz NR'de, Present'te ve yükselticiden sonra açık olsa da yayımlanan Sade çalışır; 32 bit oyunda menüde görünmez.

### Denenen hafifletme (Ek 5): alınmadı

Soruyu yalnız uymazlık bu karenin 3×3 parlaklık aralığının onda üçünü geçince sormak. Sorulan piksel sert dokuda 2,5-7 kat azalıyor (`g-kar` %39 → 5, `g-sponza` 21 → 5, `g-mermer` 17 → 6, `g-gece` 15 → 6). `ghost219` aynı sınırlarla geçti (1,93 kod), üç zorunlu sınır tuttu (2,105 / 0,131 / 1,259). Ama önceden yazılan alınma şartlarından üçü tutmadı:

| Şart | Sonuç |
|---|---|
| `g-perde`'de iz en çok 0,3 puan artar | 3,00'te 1,95 → 2,27 (+0,32) |
| Tutan sınır bozulmaz | `g-duz` 2,00: NR etkisi ×0,917 → ×0,883, sınır bozuldu |
| Tutan sınır bozulmaz | `g-duz` 3,00: duvarın ayrıntısı ×0,981 → ×0,975, sınır bozuldu |

İyi yanları da var: `h-sis`'te duvarın ayrıntısı 3,00'te ×0,974 → ×0,981, figürünki ×0,989 → ×0,994. Kart yükü oyunda görülür çıkarsa buradan devam edilir (oran 0,3 yerine 0,15-0,2, yeni sahnelerle). Seçenek `2ea14203`'teki hâliyle kaldı.

## Üçüncü hâl: yumuşak kapı (`d6025561`, `e1ccdf85`, Ek 6): kaldı

Mustafa, 25 Aralık 11.47: "Hayalet izinin bazı yerlerde yükselmesini beğenmedim, ya düzelt yada bu haliyle teslim etme."

### Neden yükseliyordu

Seçenek, yeni açılan yerde ağa geçmiş olarak bir **tahmin** verir: bu kare + NR'nin orada yapacağı değişiklik, çevreden alınmış. İki yerde yanlıştı:

1. **Tahmin, çevre denk değilse yanlış.** Mermerin ortasındaki beyaz mozaik, güneş vuran şerit, tuğla: NR her parçaya başka bir şey yapıyor. Yanlış tahmin, yayımlanan Sade'nin
   bıraktığından büyük bir basamak bırakıyor. Yayımlanan Sade'de ağ figürün resmini kendisi reddediyor ve orada değişikliğinin ~%47'sini koruyor; tahminle ~%26'ya iniyordu.
2. **"Yerinde duran" kuralı.** Kamera dönerken açılan pikselin ekrandaki aynı yerinde geçen kare duvarın başka bir parçası vardı ve parlaklığı yakındı. Mermerde açılan piksellerin
   %46'sında o parça geçmiş sayılıyordu, renkleri uysa da uymasa da. Tek başına bu kural mermerdeki basamağı 2,29'dan 2,76'ya çıkarıyor (`zd` denemesi).

### Kural ve sonuç

- Adım 0 yayımlanan geçmişi olduğu gibi yazar, değişikliği yalnız alfada bekletir. Açılan dört pikselden biri çevresine bakar: geçen karenin artışları, aynı yüzeyde 24 yer. Değişikliğin ayrışması 2 kodun altındaysa denk sayılır, 3'ün üstündeyse sayılmaz.
- Adım 6 denk olanların payını 128×128'lik bölgelerde toplar, adım 4 çevredeki bölgelerin (yumuşak ağırlıkla) payına göre açar: %55'in altında kapalı, %70'in üstünde tam açık, arada yarım. 10 koddan az ayrılan piksel hiç sorulmaz.
- 18 sahnenin (h2, h4, h5) hiçbirinde iz yükselmedi. Ama zorunlu üçüncü sınır kaldı: **kaskın arkasındaki ton 3,25 kod, sınır 1,351.**
- Sebep yarım açılmak: yarısı karakterin, yarısı tahmin olan geçmiş resme yeterince benziyor, model ona güveniyor ve karakterin tonu kalıyor. Hep açık program 1,24, tek eşikli program 1,14 veriyor. Renk kısayolu da payını ekliyor: tek eşikle birlikte 1,38. Kısayol 30-45 kodda `ghost219`'u da bozuyor (2,11).

### Ölçünün kendi dağılımı

Yayımlanan program iki kez, ikincisinde her dizinin ilk karesinde tek pikselin tek kanalı bir kod farklı (2,00 / 3,00):

| Sahne | Birinci koşu | İkinci koşu | Aynı motor, seçenek hep kapalı |
|---|---:|---:|---:|
| `g-perde` | 9,9 / 11,5 | **17,6 / 18,0** | 5,5 / 6,6 |
| `g-mermer` | 37,0 / 37,5 | 35,8 / 36,1 | 34,8 / 36,2 |
| `g-sponza` | 19,1 / 23,0 | 18,3 / 22,0 | 15,7 / 19,9 |
| `g-gece` | 18,0 / 19,8 | 17,5 / 19,2 | 19,0 / 20,9 |

Ağ girdideki en küçük farkı bütün resme yayıyor. Eski tablolardaki 1-2 puanlık farkların bir kısmı buydu; mermerdeki artış değildi (ortalama basamak üç koşuda 2,18-2,29, eski seçenekle 2,97).
Bu yüzden "seçenek orada bir şey yapmıyor" sözü sayı benzerliğine değil, çıktının bit bit aynı olmasına dayanıyor.

## Dördüncü hâl: ya hep ya hiç (`b6de8325`, Ek 7): kaldı

- Bir yer ya bütünüyle açılır (pay %55'in üstünde) ya da yayımlanan geçmiş bit bit kalır. Renk kısayolu yok.
- Eklenen doku okuması piksel başına ortalama 3,6-21,5 (altı oyun resmi, hesap; kartta ölçülmedi).
- Üç zorunlu sınır tuttu: kenar izi 2,138 (≤ 2,836), açık duvar izi 0,130 (≤ 1,000), kask arkasındaki ton 1,135 (≤ 1,351).
- `ghost219` aynı sınırlarla geçti (CI, `siyah219`, doğrulama katmanlarıyla). Mozaik sahnesinde resim seçeneksizle bit bit aynı; ölçüsü çıkarılmış program 116 koda kadar ayrılıyor.

### Sınav (Ek 7): 24 sahne

Derinliksiz, 12 kare, her sahne bir kez puanlandı (15.46-16.36). Dayanak kapalı program, h2'de yayımlananın kendisi. "Azaldı": ortalama basamak iki güçte de düştü.

| Sahne | Küme | İz payı %, 2,00 / 3,00 | Ortalama basamak (kod) | Seçenek |
|---|---|---|---|---|
| `g-kar` | h2 | 19,85 / 22,45 | 1,274 / 1,345 | hiç açılmadı |
| `g-mermer` | h2 | 32,73 / 34,56 | 1,903 / 2,049 | hiç açılmadı |
| `g-sponza` | h2 | 22,61 / 25,99 | 1,305 / 1,446 | hiç açılmadı |
| `g-perde` | h2 | 6,22 → 0,90 / 7,22 → 1,02 | 0,698 → 0,262 / 0,729 → 0,317 | azaldı |
| `g-gece` | h2 | 11,71 / 13,91 | 0,790 / 0,925 | hiç açılmadı |
| `g-duz` | h2 | 0,00 → 0,00 / 0,00 → 0,00 | 0,279 → 0,166 / 0,277 → 0,169 | azaldı |
| `m-yesil` | h4 | 0,66 → 0,06 / 0,64 → 0,74 | 0,455 → 0,331 / 0,475 → 0,351 | azaldı |
| `m-mavi` | h4 | 0,00 → 0,00 / 0,00 → 0,00 | 0,210 → 0,154 / 0,224 → 0,174 | azaldı |
| `m-tugla` | h4 | 0,40 → 0,00 / 0,37 → 0,00 | 0,394 → 0,295 / 0,404 → 0,294 | azaldı |
| `m-gri` | h4 | 0,00 → 0,00 / 0,00 → 0,00 | 0,228 → 0,147 / 0,244 → 0,159 | azaldı |
| `m-koyu` | h4 | 0,00 → 0,00 / 0,00 → 0,00 | 0,252 → 0,203 / 0,249 → 0,196 | azaldı |
| `m-hardal` | h4 | 2,88 → 2,69 / 4,06 → 3,12 | 0,587 → 0,542 / 0,654 → 0,603 | azaldı |
| `r-witcher` | h5 | 10,16 / 11,57 | 0,805 / 0,847 | hiç açılmadı |
| `r-orman` | h5 | 11,13 / 15,11 | 0,886 / 0,979 | hiç açılmadı |
| `r-kemer` | h5 | 7,01 → 7,01 / 7,95 → 7,95 | 0,566 → 0,570 / 0,638 → 0,642 | neredeyse aynı |
| `r-uzay` | h5 | 0,28 / 0,47 | 0,246 / 0,272 | hiç açılmadı |
| `r-mezar` | h5 | 16,73 / 17,70 | 1,124 / 1,289 | hiç açılmadı |
| `r-lamba` | h5 | 1,15 → 1,74 / 1,21 → 1,26 | 0,460 → 0,441 / 0,508 → 0,487 | **arttı** |
| `t-gemi` | h6, yeni | 6,44 / 7,81 | 0,746 / 0,838 | hiç açılmadı |
| `t-isin` | h6, yeni | 12,25 / 14,61 | 0,947 / 1,045 | hiç açılmadı |
| `t-pus` | h6, yeni | 0,00 → 0,00 / 0,00 → 0,00 | 0,219 → 0,228 / 0,287 → 0,294 | neredeyse aynı |
| `t-savas` | h6, yeni | 9,36 / 11,05 | 0,668 / 0,783 | hiç açılmadı |
| `t-ortu` | h6, yeni | 0,89 → 0,15 / 1,05 → 0,09 | 0,389 → 0,320 / 0,397 → 0,318 | azaldı |
| `t-boya` | h6, yeni | 0,00 → 0,00 / 0,00 → 0,00 | 0,178 → 0,157 / 0,181 → 0,162 | azaldı |

| Şart | Sonuç |
|---|---|
| Sınır 2, iz hiçbir sahnede artmaz | **kaldı**: `r-lamba` 2,00'de pay 1,15 → 1,74 (izin +0,20). Basamak düştü |
| `g-perde`'de pay en çok yarı | geçti |
| Sınır 3'ün sahne ölçüsü, titreme ×1,03 | geçti, dört kümede |
| Sınır 4, ince ayrıntı ×0,98 | **kaldı**: `g-duz` 3,00'te duvar ×0,978 |
| Sınır 5, ton | geçti, dört kümede |
| Üç zorunlu sınır, `ghost219` | geçti |

Karara girmeyenler: sınır 1 dört kümede de tutmadı (kapalı sahneler ortalamayı yerinde tutuyor). Sınır 3'ün ortalaması h5'te iki güçte, h6'da 3,00'te kıl payı kaldı. Sınır 6 `g-perde`, `g-duz` (3,00) ve `m-tugla`'da kaldı.

Seçenek 2.1.19'dan çıkacaktı ve sökülmüş hâli hazırlandı ([yama](secenegi-sok.patch)). Mustafa paketi beklemeden istediği için paket seçenekle birlikte, kapalı olarak verildi.

### Sınavdan sonra: iki kalışın sebebi

Artışın tamamı tek karede, tek çizgi parçasındaydı: 11. kare, 754 noktanın 161'i 2 kod çizgisini kıl payı geçmişti, parçanın ortalama basamağı 1,46 → 1,49 koddu. Benzetime göre seçenek o karede orayı açmamıştı.

Aynı sahne iki kez daha koştu; ilk karenin tek pikselinde tek kanal bir kod farklıydı, başka hiçbir şey. İz payı (%):

| `r-lamba` | 1. koşu | 2. koşu | 3. koşu | Ortalama |
|---|---:|---:|---:|---:|
| 2,00, kapalı | 1,145 | 1,493 | 1,968 | 1,535 |
| 2,00, açık | 1,742 | 1,423 | 1,397 | 1,521 |
| 3,00, kapalı | 1,208 | 1,127 | 1,734 | 1,356 |
| 3,00, açık | 1,264 | 1,219 | 1,545 | 1,343 |

Kapalı program tek başına 1,15 ile 1,97 arasında oynuyor. Sınavdaki artış bu oynamanın içinde. Ortalama basamak üç koşuda da düştü (2,00'de 0,460 → 0,441, 0,455 → 0,435, 0,493 → 0,473).
**Bu, sonradan bakılmış bir teşhistir ve sınavın sonucunu değiştirmez.** Ek 7'de ikinci koşu bilerek yoktu. Sonraki sınav üçer koşunun ortalamasıyla kurulmalı; sınır aynı kalır.

`g-duz` da ikişer kez daha koştu. Duvarın ince ayrıntısı, açık / kapalı:

| `g-duz` | 1. koşu | 2. koşu | 3. koşu | Ortalama |
|---|---:|---:|---:|---:|
| 2,00 | ×0,9875 | ×0,9905 | ×0,9925 | ×0,990 |
| 3,00 | ×0,9843 | ×0,9880 | ×0,9896 | ×0,987 |

Sınavdaki ×0,978, yayımlanan programın eski koşusuna göreydi (0,6716). Yayımlanan programın o koşusu ile kapalı programın üç koşusu 0,6669-0,6716 arasında. Kayıp gerçek ama küçük, %1 civarı.

Betikler: `lab/kapanan/nerede.py`, `lab/kapanan/dagilim.py`.

## Yolda elenenler

| Aday | Neden elendi |
|---|---|
| Açılan yerde Ekstrapolasyon'un hesabı | Birinci geçiş yalnız iki karede bir ölçülüyor, iz öbür karede geri geliyor |
| Yalnız dolguyu düzeltmek | İzin yarısı ağın geçmişinden, kalıyor |
| Geçmiş = girdinin kendisi | Açılan yer ağın geçmişsiz cevabına atlıyor, titreme artıyor |
| Renk testleri tek başına (y4) | İz tam gidiyor, ama sisli sahnede miğferin ince ayrıntısı %8-14 azalıyor: titretilmiş dokulu yüzeyi "başka şey" sanıyor. Derinliksiz eski oyun yolunda figürün ayrıntısı %4-5 azalıyor, orada zaten iz yok |
| Renk + bu karenin vektörü (y6) | Ayrıntı duruyor, iz %0,25 kalıyor: kamera yavaşken açılan duvarın vektörü de duvarınki |
| Renk + derinlik, yumuşatmadan (y11) | İz gidiyor; figürün ayrıntısı iki karede bir %4-8 düşüyor (yukarıdaki tablo) |

Bu kusurları sınavdan önce, sınavın kendi ölçüm betiği geliştirme sahnelerinde yakaladı.

## Oyunda (Cronos, 25 Aralık akşamı)

Seçenek ilk kez gerçek kartta çalıştı. NR 5,4–5,5 ms'den 6,6 ms'ye çıktı (+1,1 ms, %20), iki gerçek kare arası 24,3 ms'den 25,3 ms'ye. Oyun sırasında açıldığı an oyun 1,66 saniye dondu. **"FPS'i düşürmeyecek" şartı tutmuyor.** Bu hâliyle 2.1.19'a girmemeli. İzin gözle azalıp azalmadığı günlükten okunmaz. Ayrıntı: [oyun raporu](../oyun-2026-12-25-aksam.md).
