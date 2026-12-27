# Erken dönüşün etkisi · Sürücü eşlemesinden sonraki tekrar

[İlk koşunun](FITRETURN.md) 57 farklı satırını arşivde tuttuk. [Sürücü deneyi](LAVASTUDY.md) aynı ikililerle 192 kontrol satırını eşleştirince üç müdahaleyi de aynı Mesa 25.2.8 ve LLVM 20.1.2 ortamında tekrarladık. Program, ağ ve shader ikilileri ilk çalışmadan kaldı. Bu tekrarın [ayrı arşivinde](evidence/fitmatched.json) iki ağdaki 144 ana ve 48 ek kontrol satırı V3 ve Larch için GitHub ile tam eşleşti. Müdahalelerin ölçümleri yerel yazılımsal Vulkan verisidir.

Toplam 5.280 kare. İki ağda 22 olay, beş yöntem, her olay için eşlenmiş iki akış ve akış başına 12 kare. İlk altı karede aynı piksel grubu izlenir. Aşağıdaki hareket sütunu üç yüzey ve iki yürüyüş hızını, ışık sütunu aynı üç yüzeyde yükseliş, düşüş ve beşinci karede başlayan parlamayı kapsar. Kayıp sayıları V3'e göre.

| Deney | Işık hatası | Kayıp / 18 | Üçüncü kare | Hareket hatası | Kayıp / 12 |
|---|---:|---:|---:|---:|---:|
| V3 | 0,714525 | 0 | 0,066827 | 0,942310 | 0 |
| Larch | 0,722421 | 12 | 0,121962 | 0,665914 | 0 |
| Erken dönüşte merkez farkı sıfır | 0,709074 | 10 | 0,041870 | 0,665929 | 0 |
| Merkez denetimi sürekli açık | 0,751730 | 11 | 0,124534 | 0,665892 | 0 |
| İki mutlak ortalamanın küçüğü | 0,735069 | 12 | 0,121993 | 0,665911 | 0 |

Erken dönüş değişikliği Larch'a göre on ışık koşulunda ortalamayı iyileştirdi, sekizinde aynı bıraktı. En belirgin kazanım base ağındaki renkli yüzey parlamasının üçüncü karesinde 0,403081 kod. Hareket için iki kazanımın yanında beş kayıp var. En büyük altı kare artışı base ağında orta tonlu yüzeyin 60 kare/s yürüyüşünde 0,000070. Düz ve tonlu yüzeylerin sekiz ek koşulunda üç müdahalenin tüm alanları Larch ile birebir aynı kaldı. Altıncı karede başlayan parlama ayrıca saklandı.

Bu tanı erken dönüşün etkisini Larch üzerinde ölçüyor. Yeni yüzey adaylarında başka değişkenler de değişti. Donanım hızı veya genel görüntü üstünlüğü çıkarılamaz.

## Yeniden denetleme

Odak dizininden `python3 -B fitmatched.py` bütün altı kare sonuçlarını, alt grupları ve uç farkları çıkarır. `python3 -B test_fitmatched.py` sürücü, ikili ve satır bozulmalarını sınar. Yeniden derleme için [ortamı](LAVASTUDY.md) hazırlayıp [önceki kaydın](GROVE-REPLAY.md) V3 klasörüyle Larch temiz kaynağını verin.

~~~sh
python3 -B fitmatched.py --fresh "$V3DIR" "$TMP/larch_clean.comp"
~~~

Program geçici alanda derleyip denetler. Geçmiş deney dosyalarına yazmaz. Eldeki ikililerle koşuyu arşive eklemek için dört ham dosyayı içeren klasör, V3 klasörü, ilk ana ve ek derleme klasörleri sırasıyla `--collect` komutuna verilir. Dosyalar `main-base.txt`, `main-alt.txt`, `flat-base.txt` ve `flat-alt.txt`. Aday başına ölçülen üç kayıt türü `AAGE`, `AROW` ve ek yüzeyler için `RROW`.
