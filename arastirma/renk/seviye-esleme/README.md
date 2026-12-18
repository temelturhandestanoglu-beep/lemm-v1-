# Seviye eşleme: 2.1.16 renk adayı (yayımlanmadı)

**Durum:** araştırma. Oyun koduna eklenmedi, 2.1.16 sürümü çıkmadı. Karar 18 Aralık 2026.

Depo sahibinin kuralı: "Gerçekten fark edecek, görüntüyü iyileştirecekse çıkar; öyle olmazsa çıkarma, araştırmaları GitHub'a kaydet."

Aşağıdaki karşılaştırmalar gerçek oyun çıktısı üzerinde değil, simülasyonda yapıldı. Fiziksel GPU yok; GPU süresi ölçülmedi.

## Sorun: 2.1.15'te ekrana giden görüntü ile oyunun kendi karesi arasındaki fark

Kaynak: 18 Aralık 2026 LemmySDR satırları ([oyun analizi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ana/evidence/2.1.15/oyun-analizi/README.md)). Koruma açık: adaptif siyah, açık renk, halo, zamansal, dither.

| Oyun, bölge | Kaynak → ekrana giden (0–255) | Algısal parlaklık farkı (ΔL\*) |
|---|---:|---:|
| World at War, siyah taban (siyahı ~23 olan sahneler) | −3 … −7 kod | ~−2,3 (−5 kodda) |
| World at War, gölge ortalaması (≤ 32) | 24,05 → 23,43 | −0,3 |
| World at War, parlak bölgeler (≥ 192, az örnek) | 212,6 → 206,2 | −2,3 |
| Call of Duty 2, gölge ortalaması | 14,99 → 16,08 | +0,4 |
| Call of Duty 2, orta tonlar (ortalama) | 97,2 → 92,4 | −2,0 |
| Call of Duty 2, orta tonlar (durağan sahne) | 103,1 → 91,9 | −4,6 |
| Call of Duty 2, parlak bölgeler (az örnek) | 212,4 → 202,2 | −3,7 |
| Call of Duty 2, doygunluk (OKLab C) | 0,01019 → 0,00897 | mutlak fark 0,0012 |

Bunlar, bir düzeltmenin en fazla ne kazandırabileceğinin üst sınırıdır: fark tamamen kapansa bile kazanç bu kadardır.

## Yöntem: bilateral ızgara ile seviye eşleme

1. Kare, 32×32 piksellik (1440p) karolara ve oyun karesinin OKLab L değerine göre 16 parlaklık dilimine bölünür.
2. Her hücrede oyun karesi ile NR cevabı arasındaki OKLab farkı (L, a, b) toplanır.
   - Her örnek, oyun karesinin o noktadaki düzlüğüne göre ağırlık alır: 3×3 L aralığı 0,02'nin altındaysa tam, 0,06'nın üstündeyse sıfır.
   - V7'de istatistikten önce iki görüntüye 5×5 kutu yumuşatma uygulanır. Böylece NR'nin eklediği ince ayrıntı (yerel ortalaması sıfır) farka karışmaz.
3. Her piksel kendi konumunda ve kendi L değerinde ızgarayı üç doğrusal ağırlıkla okur. Az örnekli hücreler `prior = 2` ile sıfıra çekilir.
4. Çıkış = NR cevabı (OKLab) + okunan fark.

Yöntem ton kaymasını iki yönde de düzeltir: World at War'daki koyulaşmayı da Call of Duty 2'deki açılmayı da. Renk tonu hücre içinde aynı olduğu sürece doygunluk kaybını da düzeltir.

## Dosyalar

- `sim.py`, işlemci karşılıkları:
  - Yapay NR modeli (`nr_model`): World at War satırlarına göre ayarlandı. Siyah taban, parlaklar, orta tonlar, bölgesel kayma, doygunluk, ton açısı ve NR ayrıntısı (yarıçap 2 keskinleştirme) içerir.
  - 2.1.15 korumasının kopyası (`guard215`): bayrak 128 (yalnız uzamsal kısım, ReduceHalo yok), 512, 1024 (kafes araması yok) ve 2.
  - LemmySDR ölçeri (`meter`): `PassiveSdr.h` ile aynı örnekleme.
  - Seviye eşleme (`level_match`).
  - Ayrıntı ölçüsü (`detail_kept2`): NR'nin bilinçli eklediği ayrıntının (keskinleştirme terimi) düzeltmeden sonra kalan oranı.
- `sahneler.py`: 11 Aralık World at War yakalamasından (`Lemmylevni-Kareler.7z`; oyun karesi olduğu için depoda değil) 1280×720 sahneler: iç mekân, sis (siyah ~24), gökyüzü + dış mekân. Ayrıca Call of Duty 2 benzeri gri, sıcak tonlu sürümleri.
- `karsilastir.py <Kareler klasörü>`: aşağıdaki tabloların hepsini üretir (iki çekirdekte ~3 dk).

Kalibrasyon: sis sahnesinde 2.1.15 koruma kopyası siyah tabanı −8 → −3, gölgeyi −2,08 → −0,90 getiriyor. Oyunda World at War'da −8 → −4 ve −1,48 → −0,62 ölçülmüştü.

## Simülasyon sonuçları (1280×720; karo 16 = 1440p'de 32)

Sütunlar: oyun karesine göre fark. "NR ayrıntısı" = NR'nin eklediği ayrıntının kalan oranı (1 = tamamı).

**World at War benzeri NR (siyahları ezen, parlakları kısan, doygunluğu +%10 artıran)**

| Sahne | Yöntem | p0.1 | Gölge | Orta | Parlak | Doygunluk | dE | NR ayrıntısı |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Sis | Ham NR | −8 | −2,08 | −0,08 | 0 | +%9,4 | 0,0076 | 1 |
| | 2.1.15 koruma | −3 | −0,90 | −0,03 | 0 | +%9,3 | 0,0045 | 0,773 |
| | Seviye eşleme V7 | −2 | −0,30 | +0,13 | 0 | −%0,1 | 0,0029 | 0,959 |
| | V7 + 2.1.15 koruma | −1 | −0,22 | +0,10 | 0 | %0 | 0,0025 | 0,844 |
| Gökyüzü + dış | Ham NR | −12 | −5,08 | −0,05 | −5,51 | +%8,9 | 0,0207 | 1 |
| | 2.1.15 koruma | −11 | −2,86 | −0,07 | −1,39 | +%8,8 | 0,0147 | 0,953 |
| | Seviye eşleme V7 | −9 | −2,13 | −0,01 | −0,05 | +%1,4 | 0,0054 | 0,928 |
| İç mekân | Ham NR | −3 | −1,53 | −1,54 | (HUD) | +%7,2 | 0,0164 | 1 |
| | 2.1.15 koruma | −3 | −1,11 | −1,26 | | +%7,0 | 0,0131 | 0,886 |
| | Seviye eşleme V7 | −3 | −1,05 | −0,02 | | +%1,2 | 0,0117 | 0,940 |

**Call of Duty 2 benzeri NR (gölgeleri açan, orta tonları ve parlakları koyulaştıran, doygunluğu −%15 azaltan)**

| Sahne | Yöntem | p0.1 | Gölge | Orta | Parlak | Doygunluk | dE | NR ayrıntısı |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Sis | Ham NR | +4 | +3,08 | +0,95 | 0 | −%14,4 | 0,0105 | 1 |
| | 2.1.15 koruma | +1 | +1,30 | +0,30 | 0 | −%11,9 | 0,0054 | 0,750 |
| | Seviye eşleme V7 | 0 | +0,09 | −0,04 | 0 | −%0,2 | 0,0016 | 0,957 |
| Gri gökyüzü + dış | Ham NR | −1 | +2,73 | −3,96 | −12,71 | −%18,7 | 0,0278 | 1 |
| | 2.1.15 koruma | 0 | +1,07 | −3,83 | −5,40 | −%14,0 | 0,0172 | 0,965 |
| | Seviye eşleme V7 | −2 | −0,18 | −0,52 | −0,15 | −%1,4 | 0,0039 | 0,922 |
| Gri iç mekân | Ham NR | −3 | +0,21 | −3,48 | (HUD) | −%17,3 | 0,0171 | 1 |
| | 2.1.15 koruma | −2 | −0,19 | −3,10 | | −%13,9 | 0,0141 | 0,908 |
| | Seviye eşleme V7 | −3 | −0,74 | −0,63 | | −%2,8 | 0,0080 | 0,940 |

İç mekân sahnesinin parlak bölgesi yalnız HUD yazısından oluşuyor. Oradaki +28/+40, NR'nin yazı kenarındaki keskinleştirmesi; hiçbir yöntem değiştirmiyor.

Diğer denemeler:
- V1: düzlük ağırlığı yok, piksel istatistiği. En iyi ton, ama ayrıntı 0,55–0,58. Reddedildi.
- V2: 4×4 kutu istatistiği. Ayrıntı 0,92, ama siyah tabanı zayıf düzeltiyor.
- V4: yumuşatmasız. Tonu V7'den biraz daha iyi düzeltiyor, ayrıntı 0,887–0,927.
- 32 dilim ya da `prior = 0,5`: belirgin değişiklik yok.
- Adım-2 örnekleme ve 32 piksellik karo (GPU planı; 3×3 yumuşatmayla denendi): tam örneklemeye yakın, gölgede en fazla 0,4 kod daha az düzeltme.

## Görünürlük değerlendirmesi

- Yan yana duran iki düz yamada fark edilebilen en küçük parlaklık farkı yaklaşık 1 ΔL\*. Oyunda olduğu gibi art arda bakılan görüntülerde bu eşik 2–3 ΔL\* ve üstüne çıkar.
- Ortalama farklar (gölge −0,3/+0,4; CoD2 orta ton −2,0) normal oynayışta görünmez. En büyükleri (CoD2 durağan sahnede orta ton −4,6, parlak −3,7, WaW siyah tabanı −2,3) ancak NR'yi açıp kapatarak doğrudan karşılaştırınca görülebilir. Parlak bölgeler örneklerin ~%1'i.
- Call of Duty 2'deki doygunluk kaybı oran olarak büyük (−%12), ama oyun neredeyse gri olduğu için mutlak fark 0,0012 OKLab. Görünür değil. Ton açısı (12°) da bu düşük doygunlukta güvenilir değil.

## Karar: 2.1.16 yayımlanmadı

1. **Kazancın üst sınırı küçük.** Fark tamamen kapansa bile çoğu yerde görünürlük eşiğinin altında; görünür olabilecek yerler yalnız açıp kapatarak karşılaştırmada.
2. **Kanıt yalnız simülasyon.** Gerçek NR cevabı ile oyun karesinin birebir hizalı çiftleri yok: 11 Aralık yakalamasında NR çıktısı yok. Bugünkü kaynakta `olcum.py`'nin beklediği `giris/nr/cikis` kaydını yapan kod da yok. Yapay NR'nin gerçek NR'yi ne kadar temsil ettiği bilinmiyor.
3. **Bedeli var.** Simülasyonda NR'nin eklediği ayrıntının %4–8'ini geri alıyor. Görüntü kalitesinden ödün verilmemesi kuralına göre bu, kazanç kanıtlanmadan kabul edilemez.
4. **GPU payı dar.** Call of Duty 2'de NR karenin %72–80'ini alıyor (9,95–11,2 ms / 13,9 ms), pay ~2,7 ms. Ek geçişin süresi ölçülmedi.
5. **Mevcut korumayla üst üste kullanılırsa** ayrıntı 0,84–0,89'a düşüyor. Açılırsa adaptif siyah ve açık renk adımlarının yerini alması gerekir.

## Kararı neyin değiştirebileceği

- **Gerçek kare çiftleri.** Aynı yerde, hareket etmeden, NR kapalı ve açık iki ekran görüntüsü: Neural Rendering kısayolu ve Screenshot kısayolu ile, INI'ye dokunmadan.
  - Bu çiftlerde `level_match` doğrudan gerçek NR çıktısına uygulanabilir: NR kapalı = oyun karesi, NR açık = cevap.
  - Gerçek karelerde kalan fark birden fazla sahnede 3 ΔL\*'nin üstündeyse ve ayrıntının en az %95'i kalıyorsa, uygulamaya değer.
- **Ayrı bir bulgu (doğrulanmadı).** Simülasyonda 2.1.15 korumasının kendisi sisli, düz sahnede NR ayrıntısının %23–25'ini geri alıyor (0,750–0,773). Kopya eksik (ReduceHalo ve 1024 kafes araması yok), oyunda ölçülmedi. Gerçek kare çiftleriyle bu da sınanabilir.

## Uygulanırsa GPU planı (yazılmadı)

- Izgara geçişi:
  - 1440p'de 32×32 karo başına bir iş grubu, adım-2 örnek.
  - Groupshared tamsayı toplamları, 16 dilim × (ağırlık + 3 fark).
  - Izgara 80×45×16×4 değer, ~0,9 MB (float32).
- Uygulama geçişi:
  - Piksel başına 8 ızgara okuması ve iki OKLab dönüşümü.
  - Mevcut `GoruntuKoruma` gölgelendiricisinin içinde yeni bir bayrak olarak; bu bayrak açıkken 512/1024 atlanır.
- Ayar varsayılan kapalı, menüde açılır. Kapalıyken çıktı 2.1.15 ile bit bit aynı olmalı. WARP'ta `sim.level_match` ile karşılaştırma.
