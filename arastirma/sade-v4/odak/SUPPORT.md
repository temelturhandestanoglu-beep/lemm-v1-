# 17. seri · Eksik katkı ile yanlış yüzeyi ayırmak

**Sade 3,00 için dört aday da reddedildi.** Mica’nın hem düz hem dokulu koyu yüzeylerde ortalama izi ve dalgalanması azaldı. Fakat 90 Hz’de ve ani duruşlarda gerileme, ince nesnelerde V3 sabitken yeni renk değişimi ve N1 kaybı var. V3 kullanımda kalıyor. 2,00 ve 1,00 için bağımsız sınama açılmadı. Sürüm veya ürün değişikliği yok.

[Ön tasarım](SUPPORT-PLAN.md) · [Katsayılar](SUPPORTFIT.md) · [Tekrar](SUPPORT-REPLAY.md) · [Gerileme kayıtları](evidence/support_regressions.json)

## Aynı modelde birlikte ölçülen sonuçlar

A ve B geçişlerinden biri güncel, diğeri geçmişe dayanıyor. Cairn güncel katkıyı korur ve karşı tarafta eksilen kısmı güncel katkıya eşit varsayar. Talus karşı taraftaki değeri faza göre tahmin eder. Mica ve Shale sırasıyla bu iki modele kalan geçmişin tahminle uyuşmadığı noktalar için ek bir düzeltme getirir. Bu düzeltme yalnız kısmi güvende etkindir. Hesap V4’ün gösterilen sonucunu değiştirir. V3 yalnız ayrı karşılaştırmadır.

### Yazılımsal Vulkan

Sayılar aynı ölçümdeki ortalama hatalardır. Küçük değer daha iyi. Son sütun 18 ışık koşulundan V3’ün gerisinde kalanları sayar.

| Yöntem | Düz iz | Düz dalga | Doku iz | Doku dalga | Renkli iz | Renkli dalga | Işık | Kayıp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V3 | 0,09646 | 0,07458 | 0,82018 | 0,64926 | 0,40768 | 0,43249 | 0,71453 | 0 |
| Shield | 0,10645 | 0,10023 | 0,63933 | 0,63797 | 0,34247 | 0,47808 | 0,52756 | 4 |
| Iris | 0,08559 | 0,07949 | 0,58480 | 0,64681 | 0,38369 | 0,44948 | 0,38823 | 2 |
| Cairn | 0,05127 | 0,05654 | 0,49929 | 0,54583 | 0,32067 | 0,39964 | 0,33850 | 2 |
| Talus | 0,05127 | 0,05654 | 0,49929 | 0,54583 | 0,32067 | 0,39964 | 0,54576 | 5 |
| Mica | 0,05127 | 0,05654 | 0,49929 | 0,54583 | 0,32067 | 0,39964 | 0,33849 | 2 |
| Shale | 0,05127 | 0,05654 | 0,49929 | 0,54583 | 0,32067 | 0,39964 | 0,54570 | 5 |

Mica’da düz iz %46,85, düz dalgalanma %24,19, dokulu iz %39,13, dokulu dalgalanma %15,93 ve ani ışık hatası %52,63 düştü. Düz koyu zemindeki sekiz koşulun birinde iz, ikisinde dalgalanma arttı. En büyük artışlar 90 Hz’de alternatif ağda +0,01174 iz ve temel ağda +0,01160 dalgalanma. Düz zeminde 60 Hz yürüyüşte altı karelik iz alternatif ağda +0,01086 arttı.

[İlk altı kare](evidence/supportlight.json) incelendiğinde dört yeni yöntem arasında fark yalnız ilk karede. Tam eksik geçmişli 16 koşulda Cairn ile Mica, Talus ile Shale eşit. En büyük Mica kaybı alternatif ağda koyu zemin parlaması, 0,34018 → 0,60008. Aynı ağda ani kararmada 0,09221 → 0,28249. Öğrenilen karşı katkının [eğitimdeki](SUPPORTFIT.md) daha düşük kestirim hatası daha iyi ışık geçişi sağlamadı.

### Ayrı CPU sınavları

[Driftwall](DRIFTWALL.md) ilk kez bu seride kullanıldı. Koyu duvar önünde dönen kasnak, hareketli gölge ve gecikmeli vektör var. Mica’da yanlış yüzey karışan merkezlerde ortalama RGB hatası 9,6780’den 8,0377’ye, açılan duvarda iz 4,5429’dan 4,2783’e düştü. Ancak açılma izi dört koşulda, son duruş RGB hatası 31 koşulda arttı. Mica’nın açık duvarında V3 sabitken 764 yeni RGB ve 1.241 yeni renk adımı var. Her satırda aşağıdaki en büyük yerel artış ayrı ayrı arandı. Kareler ve koordinatlar sıfır tabanlı.

| Mica için en büyük artış | Koşul | Kare | x, y | V3 | Mica |
|---|---|---:|---|---:|---:|
| Kare | 32x24/56/wide/0/exact | 7 | — | 6,1817 | 6,5219 |
| 5 × 5 alan | 44x33/56/fine/0/late | 23 | 27, 24 | 4,5728 | 7,7422 |
| Piksel | 44x33/56/fine/0/exact | 16 | 7, 6 | 22 | 38 |
| Renk | 44x33/32/fine/0/late | 13 | 25, 8 | 38 | 57 |

- [Chase](evidence/chase_support.json) kısmi güvende Mica RGB hatası 4,9284 → 4,5381. Açılma izi 3,7991 → 3,9174 ve duruş 3,9088 → 5,9028. Duruş 32 koşulun tamamında geriledi.
- [Glint](evidence/glint_support.json) parlama içindeki saçta hata 3,4947 → 4,3157. Mica’nın açılma izi 1,3259 → 1,0404 olsa da duruş 1,5939 → 2,7415. Güven her yerde tam olduğu için yeni dört yöntem aynı sonucu verdi.
- [43.200 kare](evidence/long_support.json) süren ayrı kamera deneyinde dört yöntemin duruş RGB hatası doğru vektörle 5,3330 → 7,0692 ve bozuk vektörle 5,4526 → 7,1154. İki grupta da 32/32 kayıp. Duruş zamanı RMS hatası sırasıyla 0,7073 → 0,5328 ve 1,1391 → 0,9216. Aynı çıkışın kareden kareye daha az değişmesi hedefe yaklaştığını kanıtlamıyor.
- [192 çizgi koşulunda](evidence/lines_support.json) renkli çizgi çiftinde 94, çizgi ile boş duvar arasında 72 yeni adım var. Ham renk farkında bu eşik aşılmadı. FP16 ardından RGB8 sonucu esas alındı. [2.304 koşulda](evidence/transfer_support.json) sayılar 854 ve 862. Yalıtılmış durumda sıfır, normal yolda sorun sürüyor.
- [Tek kod deneyi](evidence/supportprobe.json) yarım güvende, X ve Q sabitken P bir kod oynadığında V3 renk farkı 162.196 örnekte sabit. İlk fazda Cairn 429, Mica 52.860 yeni renk adımı üretiyor. Aynı girdi kümesinde yaklaşık birim ağırlıkla karşı katkıyı yeniden kurmak yerel oynaklığı büyütebiliyor.

### Gerçek NVIDIA görüntüleri ve maliyet

[Tam ve eksik katkı](SUPPORTENERGY.md) aynı Witcher 3 sahnesindeki üç stilin 96 eğitim, 288 ayrılmış bölgesinde ölçüldü. Sabit görüntüde dört yöntemin aynı merkezi kullandığı 384 bölgede bit düzeyinde doğrulandı. Toplam N3 4,05875 → 4,04997 iken 204 bölgede daha kötü. N1 7,61032 → 7,69359. Yarım güvende eksik çiftin kendi tam çıkışına en küçük sapmasını Talus verdi. Bu sonuç Mica’ya aktarılamaz. Görüntü bölmeleri hareketli bir NVIDIA referansını veya başka bir oyunu temsil etmiyor.

[Sayısal doğrulamada](SUPPORTPARITY.md) 30.058.368 kanal içinde bir FP16 ayrımı, sıfır RGB8 ayrımı görüldü. Bu, görüntüdeki renk adımlarından farklı bir karşılaştırmadır. V3’te 10.754 aritmetik komuta karşılık Cairn 11.041, Talus 11.080, Mica 11.058 ve Shale 11.096. Okuma, yazma ve bariyer sayısı 674, 131 ve 15. [Statik sayım](evidence/cost-support.json) fiziksel maliyet ölçmez. RX 9070 XT üzerinde oyun, ortalama ve düşük yüzdelik FPS, kare süreleri, takılma, giriş gecikmesi ve uzun süreli stabilite bekliyor. FG, VSync ve kuyruk ayarlarına dokunulmadı.
