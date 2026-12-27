# Yuvarlama hangi renk adımlarını değiştiriyor?

**Elm ve Cedar için son 8 bit yuvarlamada görülen 42 ve 44 adımın tamamı FP16 atlandığında da aynı piksel ve karede oluştu.** Bu nedenle yalnızca ara hesabın hassasiyetini artırmak bu iki yöntemin ince çizgi kaybını çözemez. [Önceki eşleştirme](evidence/crownsteps.json) · [Dört yolun ölçümü](evidence/roundpaths.json) · [Kod](roundpaths.py)

## Deney

192 koşulda sıcak ve soğuk çizgi arasında 18.432, çizgi ve boş zemin arasında 36.864 geçiş. Aynı işlemci çıktısının dört ayrı gözlemi yapıldı. V3 ve dört aday aynı dönüşümden geçti. Girdi veya aday değişmedi. Her yolda V3 sabit kalan konumlar yeniden seçildi. Burada sabit, R−G ve B−G farklarının iki akış arasındaki farkının bir karede değişmemesi. Yeni adım, bu merkezde adayın en az bir renk farkının bir koddan fazla değişmesi.

| Çift | Karşılaştırma | Ham | FP16 | Doğrudan RGB8 | FP16 → RGB8 | İki 8 bit yolunda ortak | Yalnız doğrudan | Yalnız FP16 → RGB8 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Elm / Cedar | Renk | 0 | 0 | 42 | 42 | 42 | 0 | 0 |
| Elm / Cedar | Boş | 0 | 0 | 44 | 44 | 44 | 0 | 0 |
| Pine / Spruce | Renk | 0 | 0 | 64 | 62 | 60 | 4 | 2 |
| Pine / Spruce | Boş | 0 | 0 | 92 | 86 | 86 | 6 | 0 |

**Ham sütunun sıfır olması bütün ham adımların küçük olduğunu göstermiyor.** Son biçimde V3’ün sabit olduğu Elm’in 42 renk konumundan yalnız 10’unda ham V3 de sabit. 42 konumun 4’ünde ham Elm değişimi zaten bir kodu aşıyor. Kalan 38’i eşiği yuvarlama sonrası geçiyor. Boş karşılaştırmadaki 44’ün 8’inde ham adım büyük. Ham V3 bu 44 konumun hiçbirinde sabit kalmadı. Dolayısıyla ham değişkenlik, V3’te son basamakta kaybolurken adayda kalabiliyor. Önceki [birlikte yuvarlama](CELL.md) deneyi benzer bir sınıra takılmıştı.

## Bir önceki konum ne oldu?

Jasper'ın çizgi rengindeki 74 sıçramasından hiçbiri Elm'de kalmadı. Elm’in 42 kaybı başka yerlerde oluştu. Çizgi kaldırıldığında Jasper'daki 56 kaybın 52'si kalktı, 4'ü sürdü ve 40 yeni olay çıktı. Elm’in renk tepe değeri 3 kod. İlk tepe `filament/normal/inside/-1/-1/wide/0` koşulunda 25. karede (49, 18). Boş karşılaştırmanın tepesi 2 kod, aynı koşulda 19. karede (49, 23).

## Kayıt yapısı

`bins` her yöntem için 16 × 16 örnek sayısı içerir. Satır V3'ün sabit olduğu yollar, sütun adayın bir kodu aştığı yollar. Sırasıyla 1, 2, 4 ve 8 bitleri ham, yarım hassasiyet, tek yuvarlama ve iki kademeli kaydı gösterir. Aynı yolun biti satır ve sütunda birden varsa bu yeni adımdır. `facts` son biçimdeki bütün yeni olayların konumlarını ve her yoldaki işaretli kanal farklarını taşır. [Doğrulama](test_roundpaths.py) ve `python3 -B roundpaths.py` ile arşiv okunabilir. Tam tekrar `python3 -B roundpaths.py --rerun`.
