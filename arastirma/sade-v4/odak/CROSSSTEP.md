# Crossleaf · Tek kodluk hareket hangi aşamada büyüyor?

**Q’nun bir kanalı bir kod değiştiğinde ham sınır korundu.** Sekiz son turda da RGB kutusuna izdüşüm bu sınırı bozdu. FP16 ve RGB8 ek olaylar üretti. [Eğitim kaydındaki](evidence/crossleaf.json) sekiz son tur ve ayrıca ölçülen b/many/free ilk turu yedi eğitim aşamasının en az birinde kaldı. [Bu CPU tanısı](crossstep.py) seçim veya yayın ölçütlerini değiştirmiyor.

## Ham Q sınırı

[Hesapta](crossleaf.py) ortak parlaklık ve ilk altı renk terimi yalnız X ve P’ye bağlı. Tek bir Q kanalı değiştiğinde kendi çıktı kanalı aynı miktarda değişir. Diğer iki kanal, değişen girdiden bağımsız iki ağırlık kümesiyle ya da paylaşılan ağırlıklarla etkilenir. Her kümedeki katsayılar negatif olamaz ve toplamları en çok birdir.

Her h değeri Q−P, Q−X veya Q−2P+X biçimindedir. İlgili girişe göre türevi birdir. h, h/(1+8X), h/(1+16|h|), h|h|/(c+|h|) ve hX için h’ye göre türevler [0,1] aralığında kalır. Dördüncü terimin türevi 1−c²/(c+|h|)², c = 1/32+X. Dolayısıyla hareket yönü pozitif alındığında bir kodluk değişimin üç kanal karşılığı da [0,1] içindedir. Her iki kanal arasındaki fark da en çok bir kod oynar.

[Sabit bankanın](test_nullprobe.py) 32.768 merkezinde altı Q yönünün tamamı her tur için denetlendi. Toplam 196.608 yönlü adreste hiçbir turda ham RGB veya üç kanal çiftinden biri sınırı aşmadı. Oynayan kanalın bir koddan en büyük sapması 8,53 × 10⁻¹⁴ koddu. Sayısal pay 10⁻¹⁰ kod. Bu çıkarım P veya ters hareketi kapsamaz.

## V3 sabitken saklanan olaylar

Her hücre **renk / RGB** sayısıdır. Renk adımı R−G ile B−G değişimlerinin, RGB adımı üç kanal değişiminin en büyük mutlak değeridir. Eşik bir kodu aşmaktır. V3 yalnız ölçümde kullanılır. V3 rengi sabit merkez sayıları P, Q ve ters yön için 162.196, 2.424 ve 2.695. Üç RGB kanalı da sabit merkez sayıları sırasıyla 162.170, 2.302 ve 2.424. Ters harekette P ile Q aynı kanalda zıt yönde birer kod oynar.

| Yöntem | P | Q | Ters |
| --- | ---: | ---: | ---: |
| common/16 | 0 / 388 | 0 / 179 | 0 / 258 |
| ash | 12663 / 4283 | 256 / 300 | 264 / 393 |
| b/linear | 1649 / 1044 | 45 / 124 | 99 / 218 |
| b/linear/free | 1626 / 1007 | 59 / 130 | 79 / 231 |
| b/many | 3473 / 1538 | 63 / 139 | 114 / 210 |
| s/many | 1194 / 425 | 48 / 130 | 97 / 241 |
| t/many | 9874 / 5660 | 82 / 148 | 135 / 204 |
| b/many/free | 3586 / 1807 | 63 / 131 | 94 / 206 |
| s/many/free | 743 / 373 | 64 / 127 | 94 / 236 |
| t/many/free | 11460 / 5578 | 98 / 150 | 159 / 245 |
| b/many/free ilk | 3377 / 1720 | 60 / 130 | 99 / 209 |

[Common/16](SPRIGJOINT.md) için gerçek kutu çıktısı ve ortak kod taşıması ayrı kaydedildi. [Ash](glademodel.py) tam güven ve sıfır merkez değişimiyle çalıştı. Önceki Common/16 saklanan renk, RGB ve taşıma sonrası renk ölçüleriyle Ash renk sayımları doğrulandı. Crossleaf ve Ash’te ek kod taşıması yok.

## Tüm Q hareketlerinde aşama sayıları

İlk üç sütun renk / RGB sayısını V3 maskesi olmadan verir. FP16 değeri 255 ile çarpıldıktan sonra, RGB8’e yuvarlanmadan önce ayrı sınandı. Her aşamada aynı bir kod eşiği kullanıldı. Son sütunda yalnız son RGB8 renk olayları, eşiği ilk kez aştıkları aşamaya göre ayrıldı. Eski olaylar kaybolup geri dönebildiğinden iki sütunun farkı yeni olay sayısını vermez.

| Tur | Kutu | FP16 | RGB8 | İlk renk aşımı kutu / FP16 / RGB8 |
| --- | ---: | ---: | ---: | ---: |
| b/linear | 249 / 2773 | 11008 / 29161 | 1334 / 3011 | 203 / 452 / 679 |
| b/linear/free | 365 / 2847 | 4319 / 29146 | 1586 / 3149 | 298 / 230 / 1058 |
| b/many | 538 / 3072 | 5836 / 28829 | 1615 / 3352 | 483 / 272 / 860 |
| s/many | 380 / 3027 | 2171 / 28557 | 1410 / 3299 | 317 / 107 / 986 |
| t/many | 820 / 2953 | 6525 / 28123 | 1908 / 3359 | 709 / 387 / 812 |
| b/many/free | 656 / 2989 | 4933 / 28918 | 1940 / 3362 | 573 / 271 / 1096 |
| s/many/free | 667 / 3086 | 3491 / 28900 | 2023 / 3397 | 559 / 180 / 1284 |
| t/many/free | 1082 / 2989 | 13901 / 29478 | 2344 / 3415 | 755 / 658 / 931 |
| b/many/free ilk | 648 / 2994 | 4810 / 28786 | 1919 / 3335 | 567 / 265 / 1087 |

Örneğin b/linear’da 13.687 numaralı merkezde Q kırmızısı 2,75’ten 1,75’e iner. Kırmızının üst sınırı bu aralıkta 2Q olduğundan kutu çıkışı 5,5’ten 3,5’e düşer. FP16 sonrasında bu kodlar yaklaşık 5,50186 ve 3,49995 olur. RGB8 çıktısı (6 / 1 / 59) → (3 / 1 / 59). Renk adımı hamda 0,93604, kutuda 2, FP16’da 2,00191 ve RGB8’de 3 koddur. Aynı kırmızı hareketini yapan 4.798 numaralı merkezde renk adımı kutuda 0,93604 ve FP16’da 0,94357 kalır. İlk renk aşımı RGB8’deki 2 kodluk adımdır.

[Tam kayıt](evidence/crossstep.json) V3 sayımlarını, her aşamada eklenen ve kaybolan adres sayılarını, tepeleri ve sıfırdan başlayan merkez indisi, kanal, yön üçlülerini içerir. [Altı test](test_crossstep.py) Q tepe adreslerini ayrıca yeniden hesaplar. Tam CPU tekrarı kayıtla birebir eşleşti.

```sh
source /workspace/scratch/env.sh
taskset -c 2 python3 -B -m unittest -v test_crossstep
taskset -c 2 python3 -B crossstep.py
```

Yeni kayıt üretmek için `--write` eklenir.
