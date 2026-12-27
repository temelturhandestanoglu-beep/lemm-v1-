# 3,00 · Tek katkı kestiriminin sabit çıkışa etkisi

**214.990.848 kanal karşılaştırmasında bit farkı sıfır.** Zircon ve Galena, Helium ile aynı çıkışı verdi. Opal ve Umber, Horizon ile eşleşti. 384 bölgede 4.478.976 piksel bulunuyor. Her yeni yöntem, slot ve duyarlık için aynı 13.436.928 kanal karşılaştırıldı.

## Deney

[Betik](gapenergy.py), `0f8b89a` sürümündeki [dört yeni yöntemi](gapmodel.py) [Helium ve Horizon](nullmodel.py) ile aynı X, P, Q üzerinde yeniden çalıştırıyor. Her yöntemi aynı 384 bölgenin iki slotunda, FP32 ve FP64 ile ayrı ayrı karşılaştırıyor. Her slotta `raw` o slotun güncel katkısı, sırasıyla P−X veya Q−P. Geçmiş yok, güven tam, yaş sıfır, merkez değişimi bilinmiyor. Bu durumda geçmiş düzeltmesi sıfır ve yeni tek katkı kestiriminin karışım ağırlığı da sıfır.

Her 32 bölgeli grupta 32 × 108 × 108 × 3 çıkış kanalının kayan noktalı bitleri tamsayı olarak karşılaştırılıyor. Böylece işaretli sıfır ayrımı da korunuyor. [Kayıtta](evidence/energy_gap.json) her stil ve bölge grubunun `identity` alanında yöntem, slot ve duyarlık başına SHA-256 özetleri ile farklı kanal sayıları yer alıyor. [Önceki 25 yöntemin](evidence/energy_nullspace.json) bölge değerleri korundu. V3, X, Q, N1 ve N3 karşılaştırmaları da aynı bölgelerde yeniden hesaplandı.

## Ölçüler

X ilk görüntü, Q ikinci geçiş, Y son sınırlamadan çıkan görüntü. Tabloda FP64 çıkışın 8 bit kod ölçeğindeki RMS uzaklıkları ve V3’e göre N3 hatası artan bölge sayıları var.

| Bölüm | Yeni yöntemler | Önceki yöntem | Y−X | Y−Q | Y−N3 | Y−N1 | N3 gerileyen |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Eğitim · 96 | Zircon, Galena | Helium | 14,031497 | 1,940499 | 3,875374 | 7,449323 | 67 |
| Eğitim · 96 | Opal, Umber | Horizon | 14,032992 | 1,942896 | 3,853204 | 7,449427 | 72 |
| Değerlendirme · 288 | Zircon, Galena | Helium | 14,532086 | 2,069363 | 4,049968 | 7,693594 | 204 |
| Değerlendirme · 288 | Opal, Umber | Horizon | 14,525634 | 2,058328 | 4,013324 | 7,693102 | 223 |

Eğitimde dört yöntem de N1 ≤ 7,46, X ≥ 14,03 ve Q ≥ 1,94 koşullarını korudu. Değerlendirmede V3’e göre N3 hatası yalnız Natural’da azaldı. İki grupta da üç stilin toplam N3 hatası düştü ve N1 hatası arttı. [Yeni](evidence/stills_gap.json) ve [önceki](evidence/stills_nullspace.json) sabit görüntü kayıtlarının diğer ölçüleri de eşleşti.

Bu denetim, aynı duyarlıkta çalışan NumPy modellerinin geçmişsiz çıktısını kapsıyor. Hareket, kısmi güven, önceki kare düzeltmesi ve Vulkan sayısal uyumu ayrı sınamalar gerektiriyor.

Odak dizininde `DATA` dokuz JPEG’in bulunduğu dizin. İlk komut piksel karşılaştırmasını yeniler, ikinci komut kayıtları doğrular.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B gapenergy.py "$DATA"
python3 -B gapenergy.py
```
