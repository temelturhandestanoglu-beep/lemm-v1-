# Ön kayıt 8: ani ışıkta yeşilimsi lekeler (23 Aralık 2026, 19:12)

Bu dosya, yeni sahnelerin hiçbiri yeni kuralla koşulmadan ve puanlanmadan önce yazıldı. Bir kez puanlanır.

## Neden
Yedinci sınavın `isik` sahnesinde ve sahibinin Black Flag Resynced'de gördüğü türden leke: ışık birden değişince duvarda, figürün yanında birkaç kare süren yeşilimsi lekeler. Ortak Hızlı'da ve Sade'de var, Gerçek 2 ve Ekstrapolasyon'da yok. (Oyundakinin aynı şey olduğu kanıtlanmadı.)

Kanıtlanan sebep: ışık değişince duvarın geçen kareden kalan payları kullanılamaz olur, yalnız ışıktan etkilenmeyen koyu figürünkiler kullanılabilir kalır. Adım 4'ün dolgusu (64 piksellik bloklar) figürün payını bütün duvara yayar ve ağa öyle gösterir. Ağ buna karşı renkle cevap verir; yanlış dolgu ağın geçmişinde de kaldığı için birkaç kare sürer.

## Kural (donduruldu: `kural8.patch`, `ea986d71` üzerine; yalnız Sade)
- **Adım 8** (yeni, 8×8'lik bloklar): kullanılabilir yerlerin ortalama rengi, ekran genişliğinin 0,225'i içinde ne kadarının kullanılabilir olduğu, bütün resmin kullanılabilir payı. Paylaşılan kuralın o sırada boş duran görüntüsüne yazılır, yeni bellek yok.
- **Adım 4**: yakında ya da bütün resimde kullanılabilir pay azsa (yakında 0,22–0,42; resimde 0,40–0,55) yer kendine benzer kullanılabilir yerlerden doldurulur. Benzeri yoksa hiçbir şey alınmaz, ağ oyunun düz resmini görür. Pay yeterliyse dolgu bugünkü paketin aynısıdır.
- **Adım 9** (yeni, ikinci geçişin sırasında): böyle bir yerin geçmişi birinci geçişin geçmişi yapılır.
- **Adım 7 ve 1**: böyle bir yerde ilk pay bu karenin cevabıdır; ikincisi ağın kendi iki geçişinden ölçülen oranla bulunur (geniş değişim birkaç kodsa 0,88'i, 18 kod ve üstündeyse 0,45'i, ince ayrıntının 0,65'i). Geniş değişim, kendisi de kullanılamaz olan ve arada sert kenar bulunmayan çevreden ölçülür.

Bloklar resmin kenarından taşarsa yalnız resmin içindeki kısmı sayılır (yüksekliği 64'e bölünmeyen çözünürlükler: 1440, 1080). Bu hatayı ürünün kendi sınaması buldu; ayar sahnelerinin boyu 64'e bölündüğü için orada görünmüyordu.

Ayarda görülen kümeler: `gi` (g-isik), `la` (lamba, namlu, simsek, yaprak, su, goz, duz, doku) ve önceki sınavlardan titrek-isik, kosan, simsek, kamyon, sutun, patlama, namlu, cakma.

## Sahibinin şartı
"Bu düzeltmelerin en son yaptığın sade düzeltmelerini bozmadığından, görüntüyü bozmadığından vb. Emin ol." Bunun için:
- Işığın değişmediği yerde resim bugünkü paketle **bit bit aynı** kalmalı.
- Önceki sınavların 50 sahnesinde kuralın dokunduğu yer sayılır (`harita_hepsi.sh`), dokunulan her sahne yazılır.
- Üç zorunlu ölçü (3,00: ortalama kenar izi ≤ 2,836, açık duvar ≤ 1,000, kask arkası ton ≤ 1,351) yeniden ölçülür.
- Ürünün kendi sınaması (`tests/sade217.cpp`) gevşetilmez. Yeni bölümü: ani ışıkta duvarın önündeki koyu figür. Bugünkü pakette ağın girdisinde duvarda figürün payından 12,26 kod var (kalıyor), yeni kuralda 0,00; ekranda en çok 2 kod (geçiyor).

## Yeni sahneler
- **Cronos yolu**, `sinav8_veri.py`, 10 sahne × 12 kare: cakim, ates, kapi, siren, mesale, patlama, orman, spot; ışığı sabit duz, doku.
- **Eski oyun yolu**, `sinav8_veri2.py`, 5 sahne × 10 kare, SDR, derinlik yok: cakim, ates, lamba, kosu; ışığı sabit duz.

Sahneler ve ölçü (`sinav8_olc.py`) kural donmadan önce yazıldı. Yazılırken yalnız resimlerine bakıldı, hiçbirinde ağ koşulmadı. Işığı sabit sahnelerde Gerçek 2 koşulmaz; orada soru yalnız bit bit aynılık (`ayni.py`, şimdiki paketin kayıtlı ağ cevabıyla). Ekstrapolasyon sınır değildir, karşılaştırma için sonradan koşulur.

## Sınırlar (iki küme ayrı, 2,00 ve 3,00; "şimdiki" = `ea986d71` paketi)
1. Işığı sabit sahnelerde (duz, doku) resim şimdiki paketle bit bit aynı.
2. Işıklı sahnelerde ilk ışık değişiminden önceki kareler bit bit aynı.
3. Yeşil fazlalığı, en kötü kare: ortalaması ≤ 0,6 × şimdiki; hiçbir sahnede %15'ten ya da 0,3 koddan fazla artmaz.
4. Duvar lekesi ve 5. siluet lekesi: ortalaması ≤ 0,85 × şimdiki; hiçbir sahnede %10 + 0,1 koddan fazla artmaz (ortalama ve en kötü kare).
6. Gövde: ortalaması ≤ şimdiki; hiçbir sahnede %10 + 0,2 koddan fazla artmaz.
7. Renk lekesi: ortalaması ≤ 0,8 × şimdiki; hiçbir sahnede %10 + 0,05 koddan fazla artmaz.
8. Titreme ortalaması ≤ 1,02 × şimdiki.
9. İnce ayrıntı her ışıklı sahnede ≥ 0,95 × şimdiki.
10. Her ışıklı sahnenin en kötü karesine gözle bakılır. Şimdiki pakette, Gerçek 2'de ve Ekstrapolasyon'da olmayan leke, hale, çizgi ya da benek hata sayılır.

Bir sınır kalırsa kalan sınır olarak yazılır. Sahibinin şartını bozan (1, 2, üç zorunlu ölçü, gözle görülen yeni kusur) bir sonuçta düzeltme pakete alınmaz.

Yazılımsal ölçümdür: Mochi'nin büyük ağı, 640×384. Oyun ve RX 9070 XT değildir.

## Ayar kümelerinde son hâl (2,00; şimdiki → yeni; ortalama)
| Küme | Duvar lekesi | Siluet lekesi | Gövde | Titreme | Yeşil, en kötü kare |
|---|---|---|---|---|---|
| Cronos yolu, `la`nın ışıklı beşi | 1,54 → 1,24 | 1,68 → 1,22 | 1,90 → 1,45 | 1,93 → 1,59 | 2,78 → 2,38 |
| Eski oyun yolu, önceki sınavların ışıklı beşi | 3,50 → 2,88 | 3,71 → 2,86 | 3,17 → 2,19 | 2,97 → 2,17 | 4,94 → 4,30 |

Yeşil fazlalığı düz duvarlı sahnelerde çok azalıyor (g-isik 4,05 → 0,78; simsek 4,14 → 0,64), namlu parlamasında ve yaprakta azalmıyor (namlu 5,32 → 6,41; yaprak 2,99 → 3,43). Bu yüzden 3. sınır eski oyun kümesinde zor. Sınır saat 18'den önce, bu sonuçlar görülmeden yazıldı; değiştirilmedi.
