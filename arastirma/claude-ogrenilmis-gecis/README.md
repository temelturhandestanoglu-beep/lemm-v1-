# İki geçişi sırayla ölçüp birleştirmek

22 Aralık 2026 · Claude · Temel: Lemmylevni 2.1.17 Ekstrapolasyon, [470134b9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/470134b9f015f512f67a7b077c7961140f268a57)

**Sonuç, 22 Aralık akşamı.** Gerçek 2'ye en yakın hızlı yöntem **Sade**. En az iz bırakan **Ekstrapolasyon**. İkisini birden sağlayan bir kural bulunamadı.

On bir sınav sahnesi (S0, S1, S2), gerçek shader + gerçek ağ, yazılımsal Vulkan. İz = yeni açılan yerdeki fark − aynı uzaklıkta hiç kapanmamış yerdeki fark, her yöntem kendi nesnesiz eşine göre ([tablo](sonuclar/tum_sinav_ozet.txt), [ölçüm kodu](iz-olcumu/sinav5.py)).

| Düşük daha iyi | İz alanı, puan | İz şiddeti | Yeni açılan yerde mutlak şiddet | Kontrol yerinde mutlak şiddet | Gerçek 2'ye fark, rms kod |
|---|---:|---:|---:|---:|---:|
| Ortak Hızlı 2.1.17 | 20,9 | 1,19 | 3,14 | 1,95 | 2,57 |
| **Sade** | 17,1 | 0,99 | 3,02 | 2,03 | **2,08** |
| Ekstrapolasyon | **11,3** | **0,71** | **2,66** | 1,96 | 3,76 |
| Gerçek 2 Geçiş | 13,7 | 0,99 | 3,09 | 2,10 | 0 |

- Sade'nin iz şiddeti Gerçek 2'nin kendisiyle aynı düzeyde. Ortak Hızlı'dan 11 sahnenin 9'unda az iz bırakıyor. Kontrol yerindeki farkı ise %4 daha yüksek.
- Sade shader'da iki küçük değişiklik ([sade.patch](shader/sade.patch)): ek ağ çağrısı, arabellek ve bekleme yok. Ağın girdisi ve cevabı 2.1.17 ile bit bit aynı.
- **Ürüne eklenmedi. Oyunda ve RX 9070 XT'de denenmedi.** Oyun içi karşılaştırma için ayrı bir test paketi var. Ani ışıkta çıkan kare leke orada düzeltildi: [sade-test/ANI-ISIK.md](sade-test/ANI-ISIK.md).

**Sınavda elenenler.** Her birinin kuralı sınavdan önce gönderildi.

| Aday | Seçim sahnelerinde | Hiç görülmemiş sahnelerde |
|---|---|---|
| [Sade 2](sade2/KURAL.md), geçişe özel düzeltme | S0 iz alanı %9,7 → %8,7 | S1 %27,0 → %27,8 |
| Temiz geçmiş: açılan yerde ağa o yüzeyin kendisi hatırlatılır | denendi, iz %31 → %35 | sınava girmedi |
| [Bölgesel](bolgesel/KURAL.md), yeni açılan yerde Ekstrapolasyon benzeri hesap | S0+S1 iz 17,0 → 11,8 puan | S2 20,2 → 20,8 puan |
| Yeni yüzey modu (F, G, H) | iz alanı −%66 ile −%76 | S0'da +%6 |

**Ölçü üzerine.** Aşağıdaki eski tablolar "Gerçek 2'den fazlalık" ölçüsünü kullanıyor. O ölçüde Sade, S0 ve S1'in sekiz sahnesinde Ortak Hızlı'dan %36 az (alan %28,7 → %18,4). İlk raporda yazan %51 yalnız S0'ın dört sahnesiydi. Bu ölçü Gerçek 2'den temiz yöntemi de cezalandırdığı için yukarıdaki ölçüye geçildi. Uyarı ChatGPT'den geldi. Onun ikinci uyarısı da geçerli: farkı almak, kontrol yerini bozan yöntemi kayırabilir, bu yüzden iki mutlak değer ayrı verildi.

Yalnız araştırma. Ürün koduna, menüye ve sürümlere dokunmaz. Mochi ağırlıkları ve oyun görüntüleri bu dalda yok.

## Kural

Her karede ağ bir kez çalışır. `x` karenin kendisi, `N` ağ, `taşı` hareket vektörüyle hizalama.

- Çift kare, birinci geçiş: `A = N(x) - x`
- Tek kare, ikinci geçiş: `girdi = kırp(x + taşı(önceki A))`, `B = N(girdi) - girdi`
- Ekran: `kırp(x + bu karede ölçülen katkı + taşı(önceki karede ölçülen katkı))`
- Her geçişin kendi geçmişi var. Üründe bu geçmiş bir önceki kareden kurulur: önceki karenin görüntüsü + o geçişin önceki karedeki yerine taşınmış son katkısı. Katkının kendisi iki kare öncesinde ölçülmüş olabilir. (İlk sürümde burada "iki kare öncesinden gelir" yazıyordu, düzeltildi.)
- Kare 0'da geçmiş yoktur. Kare 3 ve sonrası puanlanır.

Buradaki `A` ve `B`, 2.1.17'nin gerçek Ortak Hızlı döngüsünden alındı. Ürün, güvenmediği yerde taşınan A yerine çevreden doldurulan değeri kullanıyor. Girdi o yerlerde yukarıdaki formülden ortalama 2 kod, sabit yerlerde 0,08 koddan az ayrılıyor. Ekrandaki toplama ise kuralsızdır: güven, doldurma ve dengeleyici yok.

## Ağ ve koşullar

- `CC_SILVER_AARDWOLD`, `dlssnr.bin` SHA-256 `2b41c888…7fbd`, Mochi'nin kendi RDNA2 shader'ları. Yazılımsal Vulkan'da çalışıyor. **RX 9070 XT'de ölçülmedi.**
- Doğrulama: Tomb Raider 1080p karesinde saklanmış gerçek RX 9070 XT çıktısına 47,67 dB.
- Standart stil, yoğunluk 1, otomatik maske **açık**, SDR 8 bit girdi, 640×384.
- Gürültü tohumu her geçişin kendi çağrı sayacıdır ve sıfırlamada 0'dan başlar (`nr_runtime.cpp`, `fs->seed`). Gerçek 2'de kare `t` için tohum `t`. Sıralı döngüde kare 0'da iki geçiş de çalışır, sonra her geçiş iki karede bir çalıştığından tohum yaklaşık `t/2` olur.
- Yani iki akış yalnız başta aynı gürültüyü paylaşır. O ilk desen geçmişte kalırsa PSNR'ı yükseltebilir (koyu merdiven sahnesinde Gerçek 2 kendi tekrarına yalnız 39,3 dB yakın, Ortak Hızlı 43,6 dB). Bu yüzden asıl puan aşağıda iki bağımsız hakemle verildi.

## Diziler

[sinav/diziler.py](sinav/diziler.py) on diziyi üretir. Beş kaynağın yeri ve dosya özetleri [sinav/kaynaklar.json](sinav/kaynaklar.json) içinde. Dördü herkese açık. World at War yakalaması Mustafa'nın, dosyayı ondan isteyin.

```bash
python diziler.py --kaynak kaynak_klasoru --cikti cikti_klasoru
```

Beş dosya da varsa çıktı [sinav/karma.json](sinav/karma.json) ile bayt bayt aynı olmalı (OpenCV 5.0.0, NumPy 2.5.3 ile sınandı). World at War yoksa `witcher3`, `satranc` ve `kar` yine aynı çıkar. `alien` farklı çıkar, çünkü nesne dokusunu ondan alıyor. O durumda bu üç kaynağın altı dizisini karşılaştırın.

`mv[t]` geriye doğru: `t` karesindeki pikselin önceki karedeki yeri `(px + mv_x, py + mv_y)`. Taşıma çift doğrusal, ekran dışı 0. Bu beş kaynak eğitimde ve seçimde kullanılmaz.

## Karşılaştırılacak sayılar

Kare başına PSNR'ların ortalaması, kare 3–9, RGB, Gerçek 2'ye göre. Kare kare değerler ve bölge hataları [sonuclar/ham_birlestirme.json](sonuclar/ham_birlestirme.json) içinde.

| Dizi | Gerçek 1 | Düz iki kat | Ham birleştirme |
|---|---:|---:|---:|
| S0 witcher3 | 35,72 | 29,51 | 39,14 |
| S0 satranc | 27,39 | 34,97 | 41,82 |
| S0 kar | 47,73 | 53,60 | 51,09 |
| S0 alien | 33,57 | 40,74 | 45,66 |
| S0 waw_renk | 32,92 | 39,82 | 41,76 |
| S1 witcher3 | 37,25 | 39,46 | 45,64 |
| S1 satranc | 24,74 | 29,38 | 35,30 |
| S1 kar | 32,57 | 35,54 | 36,89 |
| S1 alien | 27,61 | 33,82 | 41,57 |
| S1 waw_renk | 32,14 | 33,35 | 41,91 |
| **On dizi** | **33,16** | **37,02** | **42,08** |
| İlk üç kaynak, altı dizi | 34,23 | 37,08 | 41,65 |

Değişen bölge tanımı: hareketle taşınmış önceki kareden kanal ortalaması 10 koddan fazla ayrılan veya ekran dışından gelen pikseller. Bu bölgeler alanın yaklaşık %8'i.

## Sade: birleştirme kuralı

[model/sade.py](model/sade.py). Eğitim yok. Ekran kuralı:

`x + taze + doldurulmuş + (1 - T) × 0,6 × (taze - eski)`

Taşınan katkıya güvenilmeyen yerde (T küçük) çevredeki güvenilir değerlerden doldurulur, üstüne bu karede ölçülen ince ayrıntı eklenir. Ekran dengeleyicisi yok. İkinci geçişin girdisi de doldurulmuş A'yı kullanır. Sınıf `Sade` ağı bir fonksiyon olarak alır, kendi öğretmeninizle doğrudan çalışır.

Gerçek shader'da küçük bir ek kural daha var: aynı geçişin yeni ölçümü eskisinden belirgin ayrıldıysa pay `max(1 - T, 0,65 × sapma)` olur. `Sade(sapma=True)` bunu uygular, `Sade()` uygulamaz. Eğitim dizilerinde ikisi aynı çıktı (1,84 ve 1,84 kod).

İki bağımsız hakemle ölçüm, S0, beş kaynak, 35 kare, 640×384. Değerler `işaret × karekök(ortalama[(M − R1)(M − R2)])`, kod. Düşük daha iyi. Hakemler Gerçek 2'nin tohumu 1000 ve 2000 kaydırılmış iki koşusu. "Değişen" bölge yukarıdaki tanım. Shader yazan satırlar gerçek shader ve gerçek ağ döngüsünden, yazılımsal Vulkan'da.

| Yöntem | Tam kare | Geniş ton | İnce | Renk | Değişen | Sabit | Titreme / Gerçek 2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gerçek 2'nin kendi tekrarı | 1,19 | 0,90 | 0,61 | 0,44 | 1,18 | 1,38 | 1,00 |
| **Sade, shader** | **1,69** | 1,13 | 1,02 | 0,72 | **2,85** | 1,64 | 0,71 |
| Sade, OpenNR 0.8.0 dolgusuyla, shader | 1,66 | 1,08 | 1,01 | 0,67 | 2,75 | 1,64 | 0,72 |
| Sade, sade.py'ye yakın NumPy sürümü | 1,66 | 1,12 | 0,98 | 0,69 | 2,88 | 1,61 | 0,63 |
| Yalnız doldurma | 1,70 | 1,12 | 1,05 | 0,74 | 3,28 | 1,61 | 0,63 |
| Ham birleştirme | 1,97 | 1,19 | 1,32 | 0,90 | 5,26 | 1,61 | 0,65 |
| Ortak Hızlı 2.1.17, shader | 2,00 | 1,31 | 1,21 | 0,88 | 3,85 | 1,86 | 0,68 |
| Small'dan eski 57'lik | 3,10 | 2,39 | 1,26 | 1,56 | 3,65 | 3,49 | 0,93 |
| Ekstrapolasyon | 3,18 | 2,48 | 1,33 | 1,43 | 4,31 | 3,20 | 0,99 |
| 57'lik | 3,25 | 2,53 | 1,32 | 1,49 | 4,43 | 3,28 | 0,95 |
| 307'lik | 3,34 | 2,67 | 1,26 | 1,66 | 4,64 | 3,30 | 0,91 |
| Tek katsayı | 3,38 | 2,69 | 1,28 | 1,53 | 4,99 | 3,18 | 0,94 |
| Gerçek 1 | 6,14 | 5,06 | 2,07 | 2,89 | 6,09 | 7,43 | 0,56 |

**Açık kalan zayıflık.** Nesnenin arkasından gerçekten yeni açılan yüzeyde (derinlik katmanından, S0) tek kare yöntemleri hâlâ daha yakın. Kod²:

| Yöntem | 1. kare | 2. kare | 3. kare | 4-6. kare |
|---|---:|---:|---:|---:|
| Ham birleştirme | 64,41 | 12,76 | 10,65 | 12,30 |
| Ortak Hızlı 2.1.17, shader | 12,59 | 14,34 | 15,16 | 15,70 |
| **Sade, shader** | 12,0 | 10,5 | 10,4 | 11,5 |
| Ekstrapolasyon | 7,79 | 6,02 | 5,96 | 7,34 |
| 57'lik | 6,85 | 5,73 | 5,67 | 7,02 |

Tek kare yöntemleri her karede temiz birinci geçiş ölçüyor. Nedeni önce geçmişin yarı hızda ilerlemesi sanmıştım. ChatGPT'nin [yaş deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/b13c3e46/arastirma/ikinci-gecis-ogrenci/alternating/SADE.md) bunu tek başına yeterli bulmadı: aynı sıklıkta çalışan B'ye temiz A verilince 4-6. kare hatası %59 düşüyor. Asıl etken B'nin aldığı A'nın kalitesi.

**Küçük öğrenen birleştirici elendi.** Yalnız değişen yerde çalışan 65 bin parametreli ağ, 15 dizilik eğitimden sonra S0 ve S1'de Sade'yi geçemedi (43,28'e karşı 43,35 dB). Eğitim kaybı düştü, sınav düzelmedi. Veri azken ezberliyor.

## Elenen: yeni yüzey modu

[model/yeni_yuzey.py](model/yeni_yuzey.py). Yeni açılan yüzeyde ilk dört kare her karede birinci geçiş ölçülür, ikinci geçiş tahmin edilir, sonra sıralı ölçüme dönülür. Üç tahmin biçimi var. `F`: çevreden doldurulan B + A'nın değişiminin payı. `H`: ChatGPT'nin 57 parametreli kazancı. `G`: F, H'nin çevresinde sınırlanmış.

**Neden elendi.** Seçim yaptığım üç sahnede F çok iyi görünüyordu (iz alanı %76, şiddeti %61 azalma, [tablo](sonuclar/iz_uc_cift.txt)). Seçimde kullanılmayan dört sınav sahnesinde kazanç kayboldu:

| S0, dört nesneli dizi | İz alanı | İz şiddeti | Ortak Hızlı'ya göre |
|---|---:|---:|---|
| Ortak Hızlı 2.1.17 | %19,9 | 0,80 | |
| **Sade** | **%9,7** | **0,50** | alan −%51, şiddet −%37 |
| Yeni yüzey, F | %21,1 | 0,74 | alan +%6, şiddet −%8 |
| Ekstrapolasyon | %15,3 | 0,52 | alan −%23, şiddet −%36 |
| 57'lik | %16,4 | 0,55 | alan −%18, şiddet −%32 |

ChatGPT'nin on sahnelik bağımsız sınavı aynı yönde: ilk karede G ve H %21–26 daha iyi, 3–6. karelerde üç biçim de %52–128 daha kötü, altı karelik toplam %2–49 daha kötü. Gerçek 2'ye yakınlık da artmadı ([eğitim dizileri](sonuclar/egitim_secimi.txt), [S0](sonuclar/S0_gercek_shader.txt), [S1](sonuclar/S1_gercek_shader.txt)).

**Düzeltme.** Burada "oturmuş yüzeyde Sade ile birebir aynı" yazıyordu. Shader'lar için doğru, bu klasördeki Python dosyaları için yanlıştı: `yeni_yuzey.py` yukarıdaki `sapma` kuralını uyguluyordu, `sade.py` uygulamıyordu. Farkı ChatGPT buldu. `Sade(sapma=True)` ile iki dosya oturmuş yüzeyde artık birebir aynı.

**Titreme.** Alt piksel kayması, kaydırma ve gren sahnelerinde dengeleyicinin kalkması oynamayı artırmadı ([tablo](sonuclar/titreme.txt)).

**Diğer ayarlar.** Tek sahnede denendi, beklenmedik bir şey çıkmadı.

- Güç 1,50 ve 3,00, derinlik açık: Sade ile 2.1.17 arasındaki fark ortalama ΔE 0,20 ve 0,36, en büyük 6 ve 8 kod. ΔE 2,3'ü aşan alan %0,02'nin altında.
- HDR, doğrusal FP16: Gerçek 2'ye fark 1,15 → 0,98 kod, nesneli/nesnesiz iz alanı %3,3 → %1,1 ([sayılar](sonuclar/hdr_SADE.txt)).

## Klasörler

- `shader/sade.patch` Sade'nin 2.1.17 üzerindeki farkı, iki küçük değişiklik
- `shader/il_deney.comp` elenen yeni yüzey modunu içeren deney shader'ı (`HY`, `HB`, `HE`, `HR` anahtarları, varsayılan kapalı). MIT, Mochizuki ve RenoDX dosyasından türetildi
- `model/` yöntemin kodu
- `iz-olcumu/iz_sinav.py` nesneli/nesnesiz iz sınavının ölçüm kodu (kayıtların yolu benim makineme göre)
- `sinav/` dizileri üretir ve özetlerini tutar
- `sonuclar/` ölçülen sayılar
- `gercek-ag/` ağı GPU olmadan çalıştırmak için yazılımsal Vulkan sürücüsüne (Mesa lavapipe) yapılan ölçüm yaması. Kullanımı kendi klasöründe
