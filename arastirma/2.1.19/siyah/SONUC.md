# Koyu siyahta ton lekesi: iki sebep, iki düzeltme

24 Aralık 2026. İstek: "cod 2 gibi eski oyunlarda karanlık siyahta böyle ton değişimlikleri oluyor" ve "AC Black Flag Resynced'de yeşillenme demiştik, ona da bak". Hepsi laboratuvar sonucudur (yazılımsal Vulkan, gerçek ağ, 640×384). RX 9070 XT'de ve oyunda denenmedi, FPS ölçülmedi.

## 1. SDR siyah geri alma, "Otomatik"

**Sebep:** Otomatik, 32×32'lik bloğun **en parlak** pikseline bakıp bloğu ya düzeltiyor ya bırakıyor. Karanlık duvarda biraz parlak bir piksel olan blok kaldırılmış kalıyor, yanındaki indiriliyor; arada 2–6 kodluk sert kenar çıkıyor. Parlak cisim gezdikçe leke de geziyor.

**Yeni kural** (`legacy_dark.hlsli`): her piksel kendi karanlığına göre. Oyunda 0 kodda tam, 15,6 kodda sıfır, arası yumuşak. Bloktan yalnızca koyu piksellerin ortalama kalkması okunur. 15,6 kod ve üstü hiç değişmez, en çok 6,4 kod alınır, oyunun siyahının altına inmez. Kapalı, Her blok ve Yumuşak bit bit aynı. Bir tam ekran geçişi eksik.

| Sade, gerçek ağ | Basamak (2 kod ve üstü piksel) | 3 kod ve üstü | Tutmayan sınır |
|---|---:|---:|---|
| Birinci sınav, 8 yeni sahne (ilk rampa) | 13.488 → 133 | 10.928 → 49 | 4: motor 41 piksel (20) ve kontrast 1,128 (1,12); kol-2 kontrast 1,122; yeşil bar 0,39 kod (0,30) |
| İkinci sınav, 6 yeni sahne (son rampa), 3,00 | 954 → 1 | 130 → 0 | yok |
| İkinci sınav, 2,00 | 777 → 0 | | 1: talos-gece oynama 0,31 (0,30) |
| Siluet, 3 sahne | 3.634 → 44 | 2.782 → 0 | sınav değil |
| Ekstrapolasyon 3,00, 3 sahne | 2.079 → 171 | 1.643 → 19 | 1: kol-3 oynama 1,44 (1,30) |

### Gerçek geçişler: bir kez, son geçişten sonra

**İlk hâl elendi.** Siyah her geçişten sonra geri alınınca sonraki geçiş daha koyu bir resim görüyor ve aydınlık yerleri de başka çiziyordu: en parlak yerde 2 geçişte 1,8, 3 geçişte 8 kod. 3 geçişte silueti çevreleyen 3 kodluk kenar 408'den 2.039'a çıkıyordu.

**Şimdiki kural** (ürün kaydı `8f657415`): ara geçişlere dokunulmaz. Son geçişten sonra bir kez, piksel kapısı ve ölçü oyunun kendi karesinden okunarak alınır; üst sınır geçiş sayısıyla çarpılır. Tek geçişli yöntemlerde sonuç bit bit aynı.

| Üç yeni sahne (siluet-karakter, sponza-gece, kol-3) | 2 geçiş | 3 geçiş |
|---|---:|---:|
| 15,6 kod ve üstünde değişen piksel | 0 (ilk hâlde 506.363) | 0 |
| Basamak, 2 kod ve üstü | 426 → 80 | 708 → 558 |
| Basamak, 3 kod ve üstü | 137 → 1 | 226 → 141 |
| Kapalı resme göre eklenen 3 kodluk kenar, siluet | 114 → 103 | 408 → 462 |
| Aynısı, öbür iki sahne | 0 | 27 → 2 |
| Koyu rengin oyuna uzaklığı, siluet | 10,8 → 3,4 | 16,2 → 5,9 |

**Tutmayan sınırlar:** basamak en çok bugünkünün %10'u olacaktı; 2 geçişte %19, 3 geçişte %79. 3 geçişte siluette ağ, oyunun 3–8 kodunu 41 koda kaldırıyor; kapı o aralığın içinden geçtiği için basamak kalıyor.

### "Her blok" ile fark

Mustafa oyunda "Her blok"u daha güzel buldu, sebebi lekelerin gitmesi. Dokuz sahnede eklenen kenar: Otomatik 3.149, Her blok 899, yeni Otomatik 520. Her blok bedelini orta tonlardan alıyor: 1–5 kod kararma, piksellerin %24'üne kadarı oyunun da NR'nin de altında, karanlık ormanda %12 tam siyah. Yeni Otomatik'te bunlar yok.

## 2. Ekstrapolasyonun siyahı

**Sebep:** Ekstrapolasyon NR'nin kattığı ışığı OKLab açıklığında uzatıyor. O ölçek küp kök: kod 0 ile kod 1 arası, kod 20 ile 35 arası kadar geniş. Oyunun tam siyahı bu yüzden bir ton açığından **parlak** çıkıyor (3,00'da 22 koda karşı 14; iki gerçek geçişte ikisi de 6). Siyahta gri leke, parlak yazının çevresinde yeşilimsi hale olarak görünüyor. SDR siyah ayarı en çok 6,4 kod aldığı için kapatamıyor. Sade'de yok.

**Düzeltme** (`st_shown`): fark alınırken kod 1'in altındaki her açıklık bir sayılır. Piksel başına iki en-büyük işlemi, menüde yeni ayar yok. Oyunda ve NR cevabında bu kadar koyu yer yoksa sonuç bit bit aynı.

**Sınav** (`ON-KAYIT-EKSTRAPOLASYON-SIYAH.md`, yedi yeni sahne; beşinin siyahı kaynağın kendisinden, biri Mustafa'nın WaW duraklatma karesi):

| Sahne | Siyahta iki gerçek geçişe uzaklık (kod) | Titreme |
|---|---:|---:|
| oda | 0,85 → 0,79 | 0,332 → 0,308 |
| revak | 0,55 → 0,39 | 0,317 → 0,307 |
| araba | 2,29 → 0,73 | 0,556 → 0,403 |
| hangar | 3,73 → 0,74 | 1,142 → 0,478 |
| kart | 7,40 → 1,27 | 0,255 → 0,170 |
| lamba (denetim) | bit bit aynı | |
| waw-duraklat-2 | 2,60 → 0,71 | 0,163 → 0,091 |
| **Toplam** | **4,22 → 0,88 (%79 az)** | |

3 kod ve üstü basamak, SDR siyah Otomatik ile birlikte: 109.888 → 81.333.

**Tutmayan üç sınır:** hangar'da 6 kod üstünün ortalama değişimi 0,718 (0,5) ve p99,9'u 12 kod (4); hangar'da parlama 2,72 kod (1,5); waw-duraklat-2'de p99,9 9 kod (4). Hepsi siyahın bitişiğindeki pikseller: eski kural siyahın abartılı farkını komşusuna da taşıyordu. Değişen o piksellerde iki gerçek geçişe uzaklık azalıyor (3,00): hangar 6,03 → 2,06, parlayanlar 5,09 → 3,81, WaW 6,99 → 2,98. Sınırlar sonradan gevşetilmedi.

**Elenen tabanlar:** kod 2, 3, 4, 6. Kod 2 geliştirme sahnelerinde tam siyahta kod 1'den kötü (1,42'ye karşı 0,87) ve daha çok piksele dokunuyor; 3 ve üstü 1–2 kodu fazla karartıyor.

## 3. Black Flag'deki yeşil

- Oyun aynı yoldan geçiyor: 8 bit SDR, 2128×1200.
- Siluet sahnesinde ikisi de yeniden üretildi: Otomatik'in NR'nin kaldırdığı yeşilimsi saçta bıraktığı basamaklı siyah yama (Sade ve Ekstrapolasyon) ve Ekstrapolasyon'un parlak kenar çevresindeki yeşilimsi halesi.
- Sade'de koyunun oyuna renk uzaklığı 11,5 → 5,9, yeşil fazlası 1,28 → 0,78 (oyunda −0,50). NR'nin kendi yeşili azalıyor, bitmiyor.
- **Oyunda kanıtlanmadı.** Yama gider, silueti NR'nin boyadığı hafif yeşil kalabilir.

## Yan etki

Aydınlık ve karanlığın karıştığı sahnelerde siyahlar bugünkünden 2–4 kod koyu olur. Oyunun kendi siyahına yaklaşma yönünde.

## Laboratuvar tuzağı

Gerçek ağın 32 şeritli sürücüsü blok resmini (RGBA32F) yanlış okuyup yazıyordu: lekeleri önceki sınavlarda bu yüzden göremedim. İlk gerçek geçiş ve Ekstrapolasyon sonuçları bu yüzden atıldı. Şimdiki sayılar ya değiştirilmemiş sürücüde oynatma, ya da blok resmi RGBA16F olan laboratuvar derlemesi.
