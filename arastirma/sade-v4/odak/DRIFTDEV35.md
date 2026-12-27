# Drift geliştirme tekrarı · Mast, Davit ve Cleat

**İkinci ağda erken duruşla birlikte görülen üç dalgalanma kaybı da sürüyor.** Güç 3,00. [İlk sınav](DRIFT34.md) yalnız Pinion içindi. Bu tabloda 52 koşullu ölçümün dışındaki 12 geliştirme koşulu var. İlk ölçümü bu sonuçlara eklemek aynı sahneleri iki kez sayar.

[Koşucu](DRIFTRERUN35.md) · [Sabit liste](evidence/drift35a_methods.json) · [Yakalama](evidence/drift35a_record.json) · [Puan](evidence/drift35a_score.json) · [Ham denetim ve konumlar](evidence/drift35a_review.json) · [Okuyucu](driftdev35.py)

İki vekil ağ, 448×256. Yazılımsal Vulkan tekrarında V3 ve üç yeni program 2.304 kare üretti. V3 ilk yakalama ile bayt bayt aynı. 11 eski yöntemin ilk kayıtları korunarak tekrar puanlandı. Puan SHA-256 değeri iki okumada da `c0eb675beae4a0fcbf4d05f5e9c12929e9f36e68078008311f5350fddbe86aca`. Okuyucu hem arşivde hem yeni çalışmada tüm blokların özetlerini, kılavuz karşılaştırmalarını, 196.824 merkezi, 984.120 geçişi ve yüzey ayrımını denetler.

| Program | İz MAE | Dalga RMS | Renk RMS | Sıçrama | Taşma işareti |
|---|---:|---:|---:|---:|---:|
| V3 | 0,778362 | 0,921469 | 1,081793 | — | — |
| Pinion | 0,216893 | 0,776498 | 0,717164 | 4.783 | 1.221 |
| Mast | 0,216886 | 0,776397 | 0,717000 | 4.783 | 1.221 |
| Davit | 0,216886 | 0,776397 | 0,717000 | 4.783 | 1.221 |
| Cleat | 0,214926 | 0,775043 | 0,716753 | 4.783 | 1.218 |

Davit'in V3'e göre ortalama azalışları sırasıyla %72,136, %15,744 ve %33,721. İz ve renk ortalamaları her koşulda V3'ün altında. Dalgalanma için aşağıdaki artışlar **kayıp**. Erken duruşlu dizinin tamamı ölçülüyor.

| İkinci ağ, erken duruş | Doğru vektör | Taşan vektör | Eksik vektör |
|---|---:|---:|---:|
| Pinion | %3,285 | %3,975 | %2,709 |
| Mast | %3,259 | %3,955 | %2,691 |
| Davit | %3,259 | %3,955 | %2,691 |
| Cleat | %2,982 | %3,712 | %2,308 |

## Yerel sonuç

- Mast ve Davit'in 12 koşulun her birinde örtücülü ve örtücüsüz altı görünür yaştaki merkez kayıtları birebir aynı. Pinion'a göre koyu alandaki dokuz geçişte toplam 466 kod² iyileşme var. Hiçbir geçişte hareket hatası artmadı. [İnce çizgideki kayıp](DRIFTLOSS35.md) değişmedi. Bu yüzden [36. tur](SPAR36-PLAN.md) ilk açık karedeki kanal yönünü sınıyor.
- Cleat'in Pinion'a göre net koyu hareket enerjisi 592 kod² daha yüksek, taneli alanda 7.213 ve çizgide 46 kod² daha düşük. Altı koyu ve 67 taneli sıçrama kayboldu. Başka 73 taneli sıçrama eklendi. Salt toplamı değişmedi. Üç yöntemde de Pinion'a göre temiz eş değişimi yok.
- Üçünde ortak en yüksek yerel hareket artışı taşan rehberle geç duruşta, ikinci ağın 11. karesinde dünya (143,101). Enerji 677, V3 6. En büyük 5×5 pencere artışı 1.484 kod². Kare ortalaması bazında en yüksek artış ikinci ağ ve taşan rehberle erken duruşlu dizinin 2. karesinde. Tek bir noktanın veya tek bir dizinin iyileşmesi bu kayıpları kapatmıyor.

```bash
source /workspace/scratch/env.sh
python3 -B -m unittest test_driftdev35 test_driftrerun35
python3 -B driftdev35.py /workspace/scratch drift35a
```

Bu tekrar [35. tur raporundaki](MAST35.md) ilk Drift sınavından ayrı tutulmalı. Fiziksel kart süresi veya oyun doğrulaması içermiyor.
