# Sade V4 Spar · V3 ile karşılaştırma · Güç 3,00

**Ana testte daha az iz, ani duruşta üç kaybın üçü giderildi.** Koyu zeminde fren sorunu ve V3 sabitken oluşan renk sıçramaları sürüyor. Kullanım kararı V3.

[Model](SPAR36-PLAN.md) · [Kod](spar36.py) · [Yerel analiz](DRIFTLOCAL36.md) · [52 koşul](evidence/spar36_review.json) · [12 koşul](evidence/drift36a_review.json) · [Mast karşılaştırması](evidence/drift35a_review.json) · [Rapor üreticisi](durum36.py)

Her aday ayrı tek program olarak iki vekil ağla yeniden yürütüldü. Toplam 6.528 + 2.304 yazılımsal Vulkan karesi. Aşağıda artı işareti hata artışını gösterir. Ana test ve Drift geliştirme verisi. Bağımsız kabul ölçümü yapılmadı. İz, olaylı ve örtücüsüz eş arasındaki RGB8 ortalama mutlak farkıdır. Dalga ardışık farkın, renk ise karşıt renk farkının RMS değeridir.

| Küme ve yöntem | İz | Dalga | Renk | V3 sabitken sıçrama | Yeni taşma işareti |
|---|---:|---:|---:|---:|---:|
| Ana 52 · Spar | −%71,098 | −%31,543 | −%43,875 | 17.188 | 5.606 |
| Drift 12 · Mast | −%72,136 | −%15,744 | −%33,721 | 4.783 | 1.221 |
| Drift 12 · Spar | −%72,650 | −%19,311 | −%40,817 | 4.783 | 747 |
| Drift 12 · Yard | −%72,593 | −%18,922 | −%40,742 | 4.783 | 747 |
| Drift 12 · Jib | −%72,518 | −%18,270 | −%40,433 | 4.783 | 747 |

### Neler değişti?

- İkinci ağın erken duruşunda Mast'ın dalgalanması doğru, taşan ve eksik rehberde sırasıyla +%3,259, +%3,955 ve +%2,691. Spar'da −%4,465, −%3,701 ve −%5,084. Üç yeni programın hiçbirinde 12 koşuldan birinin iz, renk veya dalga ortalaması V3'ü aşmadı.
- Ana 52 koşulda üç yeni programın izlenen olay ve temiz RGB8 değerleri Mast ile aynı. Bu nedenle [koyu fren](evidence/mast35brake.json) enerjisi 219.380 → 228.407 (+%4,11), 11.540 sabit renkli adımda 1.837 yeni sıçrama ve [tek piksel tepe noktası](FRINGE36.md) 10 → 1.337 kod² korunuyor. Toplam 3.065.400 geçişte Spar'ın hareket hatası 1.322.690 noktada daha düşük, 275.006 noktada daha yüksek. Tekrarlanan adresler farklı zaman ve koşullarda tekrar sayılır.
- [Statik hesap](evidence/spar36cost.json) perf biçiminde 10.754 → 12.065 aritmetik komut (+%12,19). Görüntü okuma, yazma ve bariyer sayıları sabit. Bu gözlemden FPS veya giriş gecikmesi sonucu çıkarılamaz.

### Açık kalan doğrulamalar

Bu sonuçlar gerçek karakter, saç, bitki, derinlik, materyal veya NVIDIA üstünlüğünü kanıtlamıyor. Gerçek RX 9070 XT oyun testi ve 2,00 ile 1,00 düzeyleri tamamlanmadı. En ciddi iki sorun gerçek renk geçişinde yeşil ve kırmızı dengesinin kayması ve güvenilmez komşu tepkisinin merkezde kullanılması. [Sonraki kenar deneyi](BALLAST37-PLAN.md) bu ikinci etkiyi ayrı tutuyor. [PRISM37](PRISM37-PLAN.md) henüz seçimde kullanılamaz.

Raporu odak dizininde aşağıdaki komutlarla yeniden üretebilirsiniz.

```sh
source /workspace/scratch/env.sh
python3 -B -m unittest test_durum36
python3 -B durum36.py /workspace
```
