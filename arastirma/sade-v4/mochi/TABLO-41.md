# Üç güç ve iki ağda kısa şerit deneyi

Aynı ağ, güç ve girişte iki sekiz karelik tekrar eşleşmeden satır oluşmaz. Her satır ayrı bir yöntemdir. Eksik eş için sonuç çıkarılmaz. Yüzdeler aynı satırdaki V3 değerine göredir.

## Hiç örtülmeyen yüzey

| Ağ | Güç | Aday | RGB adımı, V3 → aday | Değişim | Renk adımı | Kaynağa uzaklık | Yeni renk adımı / sabit V3 | En büyük yeni adım, kare ve (x, y) |
|---|---:|---|---:|---:|---:|---:|---:|---|
| Small | 1,00 | [Chime](evidence/real/small-1-v3-chime-event.json) | 0,4240 → 0,6057 | +42,83% | +39,58% | +5,77% | 29433 / 370340 | 4 · 1 (28, 2) |
| Silver | 1,00 | [Chime](evidence/real/silver-1-v3-chime-event.json) | 0,3736 → 0,6281 | +68,13% | +54,74% | -3,54% | 9897 / 415513 | 7 · 3 (76, 19) |
| Small | 2,00 | [Aralık](evidence/real/small-2-v3-aralik-event.json) | 0,6621 → 0,8634 | +30,40% | +26,88% | +4,45% | 11389 / 145795 | 5 · 6 (74, 20) |
| Silver | 2,00 | [Aralık](evidence/real/silver-2-v3-aralik-event.json) | 0,5838 → 0,7657 | +31,16% | +24,91% | +0,63% | 7772 / 220684 | 6 · 5 (81, 20) |
| Small | 3,00 | [Spar](evidence/real/small-3-v3-spar-event.json) | 0,7964 → 0,6312 | -20,75% | -18,54% | -27,87% | 4413 / 108342 | 4 · 4 (70, 20) |
| Small | 3,00 | [Pergel](evidence/real/small-3-v3-spar-pergel-event.json) | 0,7964 → 0,7706 | -3,24% | -5,09% | -3,26% | 1902 / 108342 | 4 · 4 (60, 20) |
| Silver | 3,00 | [Spar](evidence/real/silver-3-v3-spar-event.json) | 0,6813 → 0,6248 | -8,29% | -13,59% | -23,61% | 3937 / 174328 | 5 · 2 (30, 154) |
| Silver | 3,00 | [Pergel](evidence/real/silver-3-v3-spar-pergel-event.json) | 0,6813 → 0,6998 | +2,71% | -2,91% | +1,50% | 5087 / 174328 | 4 · 2 (30, 89) |

RGB ve renk adımı ardışık karelerin RMS farkıdır. Renk hesabı R−G ve B−G farklarını kullanır. Yeni adım, V3 sabitken bu farklardan birinin bir koddan fazla değişmesidir. Kaynağa uzaklık girişe göre RGB RMS farkının değişimidir. Azalması işlem etkisinin zayıfladığına işaret edebilir. Tek başına iyileşme sayılmaz.

Small 3,00 için Pergel'in Spar'a göre sabit yüzey RGB adımı +22,09%, kaynağa uzaklığı +34,11%.
Silver 3,00 için Pergel'in Spar'a göre sabit yüzey RGB adımı +12,00%, kaynağa uzaklığı +32,86%.

## Şeridin arkasında yeni açılan yüzey

| Ağ | Güç | Aday | Ortalama mutlak hata | Yönlü iz | Ters iz | Dalgalanma | Hale göstergesi | Yeni renk / sabit V3 | Yeni hale | En büyük kayıp, kare ve (x, y) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| Small | 1,00 | [Chime](evidence/real/small-1-v3-chime-stripe.json) | +7,45% | +73,13% | -6,85% | +48,85% | +8400,00% | 1689 / 23901 | 253 | 7 · 5 (71, 68) |
| Silver | 2,00 | [Aralık](evidence/real/silver-2-v3-aralik-stripe.json) | +7,75% | +4,48% | +133,03% | +50,25% | +1,74% | 995 / 6832 | 2941 | 27 · 3 (55, 52) |
| Small | 3,00 | [Spar](evidence/real/small-3-v3-spar-stripe.json) | -14,88% | +59,08% | -11,78% | +8,82% | +379,20% | 721 / 6373 | 2501 | 11 · 1 (39, 217) |
| Small | 3,00 | [Pergel](evidence/real/small-3-v3-spar-pergel-stripe.json) | +10,52% | +118,12% | -11,40% | +31,39% | +679,53% | 938 / 6373 | 4189 | 13 · 5 (71, 230) |
| Silver | 3,00 | [Spar](evidence/real/silver-3-v3-spar-stripe.json) | -7,16% | +8,32% | -27,81% | +19,27% | -19,29% | 485 / 5645 | 1747 | 29 · 3 (55, 50) |
| Silver | 3,00 | [Pergel](evidence/real/silver-3-v3-spar-pergel-stripe.json) | +20,65% | +41,58% | -28,73% | +39,99% | +34,77% | 668 / 5645 | 6375 | 34 · 3 (55, 50) |

Her yöntem kendi şeritsiz ikiziyle eşlenir. 58.104 piksel-kare ve 43.040 ardışık adım kullanılır. En büyük kayıp V3’e göre ek mutlak RGB farkı toplamıdır. Hale göstergesi, ikizin 3 × 3 parlaklık aralığından bir kodu aşan taşmayı sayar. Kareler sıfırdan başlar. [Tanımlar](STRIPE.md) ve [ilk açılma analizi](three/COHORTS.md).

## Doğrulanan kayıtlar

* [Small 1,00](evidence/real/small-1-v3-event.json) için V3 doğrulandı. Chime ve ikizi ölçüldü.
* [Silver 1,00](evidence/real/silver-1-v3-event.json) için V3 doğrulandı. Chime yalnız şerit ölçüldü.
* [Small 2,00](evidence/real/small-2-v3-event.json) için V3 doğrulandı. Aralık yalnız şerit ölçüldü.
* [Silver 2,00](evidence/real/silver-2-v3-event.json) için V3 doğrulandı. Aralık ve ikizi ölçüldü.
* [Small 3,00](evidence/real/small-3-v3-event.json) için V3 doğrulandı. Spar ve ikizi, Pergel ve ikizi ölçüldü.
* [Silver 3,00](evidence/real/silver-3-v3-event.json) için V3 doğrulandı. Spar ve ikizi, Pergel ve ikizi ölçüldü.

Sahne 320 × 320 yapay hareketli şerittir. İki tekrarda değişmeyen örnekler iki kez sayılmaz. Bu sonuçlardan bağımsız oyun kalitesi, NVIDIA üstünlüğü, gerçek ekran kartı performansı veya üretilen karelerin kalitesi çıkarılamaz. [Kapsam ve eksik ölçümler](MATRIX.md).
