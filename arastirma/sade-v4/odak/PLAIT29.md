# Sade V4 · 29. tur · 3,00

**Stabil test paketi için aday çıkmadı.** [Tuck, Plait ve Twill](PLAIT29-PLAN.md) aynı 44 geliştirme koşulunun 10'unda dalgalanmayı V3'ün üzerine çıkardı. Üçü de [ilk sekiz koşulun alan denetiminde](REJECT29.md) elendi. Aşağıdaki sonuçlar hatanın kaynağını araştırmak için hesaplandı. V3 kullanımda kalıyor.

## En iyi görünen sonuç nerede bozuldu?

İki levha testinde Twill, Shuttle'a göre renk sıçramalarını 5.391'den 3.361'e düşürdü. Sabit kamera ve iki hareketli örtücü içeren bu grupta düşüş %37,66. Öteki üç grupta toplam 1.221 ek sıçrama görüldü. Tüm koşullarda net düşüş %7,16 oldu. Her konum aynı yaşta tek tek eşlendiğinde 2.303 sıçrama kayboldu ve 1.494 yeni sıçrama doğdu. İki levhada taşma işaretleri 216'dan 231'e çıktı.

| V3 sabitken bir kodu aşan renk adımları | Shuttle | Tuck | Plait | Twill |
|---|---:|---:|---:|---:|
| Duvar ve doku · 8 koşul | 1.172 | 1.572 | 1.572 | 1.595 |
| İki levha · 12 koşul | 5.391 | 4.282 | 3.391 | 3.361 |
| Çift saçak · 16 koşul | 2.796 | 3.170 | 3.111 | 3.111 |
| Parlama ve gölge · 8 koşul | 1.944 | 2.422 | 2.422 | 2.427 |
| **Toplam** | **11.303** | **11.446** | **10.496** | **10.494** |

## V3 ile karşılaştırma

Yüzdeler V3'e göre hata azalmasıdır. Her sütun yalnız başlıktaki yöntemin sonuçlarını içerir. Yazılımsal Vulkan'da iki sentetik ağ, 487.668 açılma merkezi, merkez başına altı açık kare ve beş geçiş. İz mutlak hataların ortalaması. Dalga ve renk, kareleri tüm merkezlerde birleştirdikten sonra alınan karekök. Bir koşulda bu üç ölçünün herhangi biri artarsa o koşul kayıp sayılır. Sıçrama ve taşma sayıları benzersiz piksel sayısı veya oyuncunun göreceği hata sıklığı olarak yorumlanmamalı.

| Ölçüm | Shuttle | Tuck | Plait | Twill |
|---|---:|---:|---:|---:|
| İz azalması | %74,04 | %73,10 | %73,96 | %74,00 |
| Dalgalanma azalması | %34,43 | %23,76 | %28,13 | %28,27 |
| Renk hatası azalması | %46,48 | %37,14 | %40,56 | %40,51 |
| Kayıp koşul | 0 | 10 | 10 | 10 |
| Yeni taşma işareti | 2.993 | 2.901 | 2.853 | 2.848 |
| En yüksek yerel adım hatası (kod²) | 1.522 | 1.522 | 1.573 | 1.573 |
| Aynı konum ve anda V3 (kod²) | 33 | 33 | 10 | 10 |

Üç yöntemin de kayıpları ikinci ağda. Koyu doku yürüyüşü, yakındaki sıcak ve soğuk saçakların sekiz alt koşulu ve 30 Hz gölge. Sonuncuda renk RMS de geriledi. Plait ve Twill için en kötü adım 2. karede (259, 82) noktasında, sıcak saçakta titreşim ve konum kayması birlikteyken gerçekleşti. En kötü 5×5 adım parlama sırasında (224, 120) merkezinde 7.549 kod² oldu. V3 aynı noktada 4.999. En kötü kare soğuk saçakta 1.388 merkezin ortalamasında 31,99 kod², aynı karede V3 9,93 kod².

## Hazırlık ve doğrulama

- İlk 768 karede [alan denetimi](evidence/reject29.json) başarısız. [Bağımsız ham hesap](plaitraw29.py) ile V3, Plum ve üç yöntemin görüntüleri yeniden okundu. Tüm piksellerin izinli alanda kalması şartı korunuyor. Bu sonuçlar başarısız olarak kayıtlı.
- Kalan 1.152, 1.536 ve 1.280 karenin V3 baytları korundu. Üç grubun her birinde yeniden hesaplanan puan dosyası özgün puan dosyasıyla özdeş. Toplam 4.736 yeni yazılımsal kare. Bunlara bağımsız kamera sınavı dahil değil.
- [Karşılaştırma](review29.py) her adayın kaynak ve derleme kimliklerini eşler. [44 koşulun verisi](evidence/plait29_review.json) ve [komut sayımı](evidence/plait29cost.json) ayrı tutulur. V3 ile aynı 674 görüntü okuması, 131 yazma ve 15 bariyer. Aritmetik komut sayısı V3'te 10.754, Shuttle'da 11.653, Tuck'ta 11.655, Plait ve Twill'de 12.043. Bu sayılardan FPS veya gecikme çıkarılamaz.
- [Dosya provası](PREFLIGHT29.md) yalnız Shuttle ve geçici kopyayla yapıldı. Güncel aygıt yoklaması llvmpipe LLVM 20.1.2, alt grup 8 ve compute32=0 bildirerek 77 ile durdu. Fiziksel RX 9070 XT, Windows kurulumu, eğitimli model, aynı adayın gerçek NVIDIA karşılaştırması, giriş gecikmesi ve uzun oyun kararlılığı bu deneyde doğrulanmadı.
- [Sonraki deney](WEFT30-PLAN.md) geçerli geçmişe ve kısmi boşluğa dokunmadan iki yöndeki kestirimi ayrı ölçüyor. Weft, Warp ve Purl ilk sekiz koşulda izinli alan dışını ve temiz eşi korudu. Önceki başarısız adayların kararı değişmiyor.

Tekrar için odak dizininde, ilk yakalamalar korunmuşken çalıştırın.

```bash
source /workspace/scratch/env.sh
python3 -B -m unittest test_plait29 test_reject29 test_review29 test_review28
python3 -B reject29.py
python3 -B plaitraw29.py /workspace/scratch/orchardsurface/tmpil6ayty9 /workspace/scratch/plait29
python3 -B review29.py /workspace/scratch plait29
```
