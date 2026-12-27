# Sade V4 araştırması · Üç güçte ilk gerçek ağ sonuçları

**V3 kullanımda kalıyor.** 3,00'da sabit kalan duvar ile hareketten sonra görünen duvar farklı sonuç veriyor. İlk adayın birindeki kazancı öbüründeki kaybı kapatmıyor. 1,00'da iki ağda da dalgalanma arttı. 2,00 için yeni sonuçlar son bölümde.

[Sayısal karşılaştırma ve kare kayıtları](TABLO-41.md) · [Yöntem ve kabul koşulları](MATRIX.md) · [Özel sürücü](README.md) · [Gösterim maliyeti](perf/README.md)

## 3,00 · Açılan yüzeyin ilk karesi

Şeridin geçtiği bölgede her yöntemin görüntüsünden aynı yöntemin şeritsiz görüntüsünü çıkardık. Böylece şerit hiç geçmeseydi aynı duvarın nasıl görüneceğini de ölçtük. Küçük değer bu tablodaki hata ölçülerinde daha iyi. Son iki satır yeni bir ihlal göstergesi sayıyor.

| Spar, kendi V3 karşılığına göre | Small | Silver |
|---|---:|---:|
| Hiç kapanmayan duvarda RGB dalgalanması | %20,75 azaldı | %8,29 azaldı |
| Yeni açılan duvarda ortalama mutlak fark | %14,88 azaldı | %7,16 azaldı |
| Ters yönde iz | %11,78 azaldı | %27,81 azaldı |
| Şeridin renginde kalan iz | %59,08 arttı | %8,32 arttı |
| Yeni açılan duvarda dalgalanma | %8,82 arttı | %19,27 arttı |
| V3 renginin sabit kaldığı açılma adımlarında yeni renk olayı | 721 / 6.373 | 485 / 5.645 |
| V3'te olmayan yeni hale göstergesi | 2.501 | 1.747 |

Small'daki %59,08 artış, küçük bir başlangıç değerinde 0,3495'ten 0,5559'a çıkış. Silver'daki %8,32 artış 2,6836'dan 2,9069'a çıkış. **İki ağda da yedi bölgenin tamamında ilk açılma karesindeki iz arttı.** [İlk kare incelemesi](three/COHORTS.md) aynı noktaları altı farklı yaşta izliyor. İlk kaybın en yüksek olduğu merkezler Small'da 1. karede (39, 217), Silver'da 3. karede (55, 50). En büyük hareket kaybı Small'da 7. karede (79, 202), Silver'da 4. karede (55, 50). Sıfırdan sayıldı.

Sabit duvarda Spar'ın girişten farkı Small'da %27,87 ve Silver'da %23,61 azaldı. Bu yüzden sabit duvarın daha sakin görünmesini tek başına başarı saymıyoruz. Renk ölçüsü bir kanaldaki ufak oynamayı büyütebilir. [Ayrı denetimde](phase/README.md) Small'da 4.413 olayın 4.239'unda, Silver'da 3.937 olayın 3.629'unda RGB kanallarının her biri en çok bir kod değişti. Yerel risk ölçüsü tek tek görülebilir kusur sayısı vermez. Yeni açılan duvarda Spar ortalama RGB kenar gücünü artırsa da V3'te olmayan 1.009 ve 1.623 yerel kenar kaybı üretti.

**Pergel** ilk iki katkıdan üçüncüyü hesaplıyor. Silver'ın sabit yüzeyinde girişten fark V3'e göre %1,50 daha yüksek. Renk dalgalanması %2,91 azaldı. RGB dalgalanması %2,71 arttı. V3'ün sabit renk adımlarında Spar'ın 3.937 olayına karşı Pergel 5.087 olay üretti. Bu üç göstergeyi birleştirmek gerilemeyi gizlerdi. İkizli sonuçlar son bölümde. Sonraki sınama aynı noktaları bir kare gecikmeyle açarak ölçüm sırasının etkisini araştırıyor.

## 2,00 · Beğenilen görüntünün korunması

Small ve Silver V3 girişleri iki tekrarda eşleşti. Silver için şeritsiz kayıtlar da doğrulandı. **Aralık** her iki katkının eksik olanını en yakın güvenilir ölçümlerden kestiriyor. Açılma, siyah noktası, renk, etki gücü, kenarlar ve hareket ayrı değerlendirilecek. [Rota ile ilk sınav](two/README.md) sayısal bir ön deney. [İkinci hipotez](two/NORMPAIR.md) tek katkıdan iki katkıyı kestirirken geçmiş görüntülerde ortalama hatayı düşürdü, fakat etkiyi fazla zayıflattığı merkezler ve bir yuvada kenar hatası arttı. Bu hipotezi elemek 2,00 V3 görüntüsünün kötüleştiği anlamına gelmiyor. Yeni karşılaştırmada tek bir bozuk geçmiş örneğine güvenmeden karşılıklı komşuların tutarlılığı sınanacak.

## 1,00 · Chime

İki ağın da şeritli tekrarları eşleşti. Sabit yüzeyde RGB dalgalanması Small'da %42,83, Silver'da %68,13 arttı. [Hareketli sınırda kaynak değişiminden arındırılmış RGB farklarının kareleri toplamı](one/SEAM.md) Small'da 20.232'den 68.441'e, Silver'da 78.815'ten 173.513'e yükseldi. İlk karede V3'e göre RGB RMS farkı sırasıyla 0,6179 ve 0,7274. En yüksek tek kanal farkı Small'da 3. karede (56, 22), Silver'da 5. karede (72, 27). Yeni açılan alanda 181 ve 296 komşu çiftinde V3'teki RGB kenarı kayboldu. Small'da 16 piksel sınırındaki ortalama kenar hatası düştü, içeride yükseldi. Chime kararlılık koşulunu karşılamıyor. Bir sonraki kontrol aynı ağın tek değerlendirmesi ile iki yuva arasındaki farkı ayrı ölçecek.

## Sınırlar ve maliyet

* İki gerçek eğitimli model, altı V3 hücresi, iki ayrı süreçte sekizer kare. 96 kare yürütüldü. Tekrarlar bağımsız sahne sayılmadı. [Toplu yürütme denetimi](batch/README.md) ayrıca 24 Silver ve 40 Small karesinde ayrı süreçlerin baytlarını ve sayaçlarını yeniden üretti. Her sekiz karede sıfırlamada iki çağrı, izleyen yedi karede birer çağrı ve yedi geçmiş tüketimi var.
* Deney 320 × 320 yapay şerit ile sınırlı. Canlı oyunda koşan karakterin izi, gerçek yüz, saç, ışık ve tüm kamera koşulları hakkında buradan yüzde verilemez. [NVIDIA kayıtları](nvidia/README.md) farklı bir eşlenmiş deney. Üç yeni güç için güncel NVIDIA üstünlüğü henüz kanıtlanmadı. İlk yeni denemeler için aynı koşullarda kabul edilmiş daha eski V4 adayı bulunmuyor.
* [SPIR-V sayımı](perf/README.md) normal karede bir gösterim adımının iki yuvasında seçili aritmetik işlem yerlerini 1,00 için V3 319/319 ve Chime 328/328, 2,00 için V3 321/321 ve Aralık 76/76, 3,00 için V3 354/354, Spar 763/798 ve Pergel 483/515 buldu. Statik sayı döngü tekrarını, kayıt baskısını ve gerçek yürütme maliyetini içermez. Hiçbir FPS veya gecikme sonucu çıkarılamaz.
* Özel llvmpipe sürücüsüyle Wave32 ve doğrulama katmanı kullanıldı. OPTIMIZED modeller, RX 9070 XT, giriş gecikmesi, mikro takılma, uzun kullanım ve 30 kaynak FPS + 2× kare üretimi açık. Hiçbir aday için geçiş, paket veya sürüm kararı verilmedi.

## Sonradan tamamlanan eşler

[Karşılaştırma tablosu](TABLO-41.md) her iki modelde üç gücün aynı deney ve tekrarlarını içerir. Önceki ara kayıtların bekleyen satırlarını bu ölçümler tamamlıyor.

* Aralık 2,00'ın ilk karesi iki modelde de V3 ile aynı. İlerleyen karelerde sabit duvarın RGB adımı Small'da %30,40, Silver'da %31,16 arttı. Renk adımı sırasıyla %26,88 ve %24,91 arttı. V3 ile en büyük fark Small'da 5. karede (71, 130) sekiz kod, Silver'da 3. karede (55, 23) on beş kod. Bunlar yeni açılan alanlardaydı. [Small 2,00 sahne kaydı](evidence/real/small-2-S0-v3.json) üç görüntü dizisindeki 30 V3 çıktısının tekrarıdır. Aralık'ın o dizilerdeki sonucunu göstermez.
* Pergel 3,00'ın iki şeritsiz eşi de tamamlandı. Yönlü iz Small'da %118,12, Silver'da %41,58 arttı. Small'da iz 0,3495'ten 0,7623'e, Silver'da 2,6836'dan 3,7994'e çıktı. Yeni açılan yüzeyde dalgalanma %31,39 ve %39,99 arttı. Aynı bölgede V3'te olmayan yerel kenar kaybı sayıları 1.451 ve 1.823. Pergel iki ağda da Spar'ın üzerinde yönlü iz üretti.
* Chime, Aralık ve Pergel her biri kendi gücünde elendi. Yeni çalışma [ağ aşamalarını ayırıyor](stages42/README.md), [derinlik yollarını sınıyor](depth42/README.md) ve [ayrı dolgu kurallarını](upstream42/README.md) araştırıyor.
