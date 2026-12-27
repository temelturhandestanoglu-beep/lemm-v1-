# Sade V4 · 31. tur · 3,00

**Shuttle'ın gölgede en kötü olduğu pikselde, 7 → 8. kare geçişinin hatası 1.522'den 2 kod² değerine indi.** Shuttle'a göre 613.080 açılma merkezinde yalnız 15 merkez ve yaş çiftinin RGB değeri değişti. Bunların etkilediği 16 zaman aralığının tamamında hareket hatası azaldı. Örtücüsüz eşin tamamı korundu. V3'ün rengi sabitken görülen 17.346 sıçramanın tamamı hâlâ var. V3 kullanımda kalıyor.

## Önceki değer, yeni değer ve kalan en büyük hata

[İç ölçüm](SHADEPROBE30.md) alt ağda gölge 30 Hz, (229,146) konumunda kırmızı giriş sıfırken çok küçük bir cevabın iki kez büyütüldüğünü gösterdi. [Değişiklik](pinion31.py) tam sınırdaki kanalı güvenilir bir ölçek tahmini olarak kullanmıyor. O kanalda ölçülmüş artım korunuyor. [Ön kayıt](PINION31-PLAN.md) ve [ham karşılaştırma](evidence/pinion31_review.json).

| Hata enerjisi (kod²) | V3 | Shuttle | Pinion |
|---|---:|---:|---:|
| Gölge, (229,146), 6 → 7. kare | 25 | 1.521 | 3 |
| Aynı konum, 7 → 8. kare | 33 | 1.522 | 2 |
| Işık grubunda yöntem başına en yüksek piksel | 677 | 1.522 | 650 |
| 52 koşulda yöntem başına en yüksek piksel | 2.225 | 1.522 | 1.445 |

Dört gölge koşulunda Pinion'un yeni tepe değeri (232,132) noktasında, ikinci ağ, 30 Hz ve 7. karede 328 kod². V3 aynı noktada 8. Farklı konumlardaki maksimumlar, aynı konumdaki V3 hatasından ayrı değerlendirilir. Yeni en ağır nokta, soğuk saçaklı ikinci ağda kaydırılmış düzende (200,117), 6. kare, ikinci açık yaş. Pinion'da **1.445**, aynı konumda V3'te **30** kod². En kötü 5×5 yama parlama 30 Hz'de (224,121) merkezli 7. karede 6.292, V3'te 5.196. Merkez başına ortalaması en yüksek kare, karşıt yönde iki levhanın hareket ettiği renkli kakma sahnesinde 5. kare. 2.043 merkezde toplam 54.562, V3'te 53.934.

**Aynı konumdaki kayıplar.** V3'e göre 3.065.400 geçişte 1.320.160 daha düşük, 1.468.054 eşit ve 277.186 daha yüksek hata ölçüldü. Hata artışının payı %9,04. 52 koşulun tamamında Pinion'un V3'ü aştığı en az bir hatalı piksel ve en az bir 5×5 bölge var. 40 koşulda en az bir karede merkez başına hareket hatası da V3'ten büyük. Burada karşılaştırılan, örtücülü görüntü ile örtücüsüz eş arasındaki RGB farkının ardışık iki karedeki değişim enerjisi.

| En büyük eş konumlu artış | Koşul ve konum | V3 | Pinion | Artış |
|---|---|---:|---:|---:|
| Piksel | İkinci ağ, soğuk saçak, kaydırma, (200,117), 6. kare | 30 | 1.445 | 1.415 |
| 5×5 toplamı | İlk ağ, kakma, karşıt hareket, (158,99), 5. kare | 402 | 4.481 | 4.079 |
| Kare ortalaması | İkinci ağ, soğuk saçak, titreşim ve kaydırma, 2. kare, 1.388 merkez | 9,929 | 16,535 | 6,607 |

Kare ortalamaları ve farkı tam sayılardan ayrı ayrı yuvarlandı. Aynı pikselde titreşimli kaydırmada da 1.445 görüldü, V3 orada 33. V3'ün kendi en yüksek hatasında ise ikinci ağ, parlama, 24 Hz, (209,133) ve 14. karede V3 2.225, Pinion 129. Bütün satırlar beş puan kaydındaki `contrasts → V3/pinion → worst_step` ve `peaks` alanlarından denetlenebilir.

## Beş geliştirme grubunda aynı aday

| Yöntem | İz azalması | Dalga azalması | Renk hatası azalması | Kayıp koşul | Yeni renk adımı | Yeni taşma işareti |
|---|---:|---:|---:|---:|---:|---:|
| Shuttle | %70,820 | %30,888 | %43,022 | 0 | 17.346 | 5.728 |
| Pinion | %70,822 | %30,917 | %43,040 | 0 | 17.346 | 5.723 |
| Spindle | %70,823 | %30,910 | %43,041 | 0 | 17.346 | 5.723 |
| Capstan | %70,169 | %29,396 | %41,131 | 1 | 18.752 | 5.754 |

Yüzdeler her yöntemin kendi örtücüsüz eşine göre iz MAE, geçiş RMS ve karşıt renk RMS hatalarının V3'e kıyasla azalması. Altı görünür yaş ve beş geçiş. Merkez sayısıyla ağırlıklandırıldı. Yeni renk adımı, V3 olaylı görüntüsünde R−G ve B−G birlikte sabitken adayın en az bir bileşende bir kodu aşmasıdır. En az bir hata ortalamasının V3'ten yüksek olduğu koşullar kayıp sayıldı. Güç 3,00. 52 koşulda her üç hata için kayıp koşul sayısının sıfır olması yerel kayıpları çözmüyor.

[İlk 44 koşul](evidence/pinion31_44.json) ayrı tutuldu. Pinion'da V3'e göre %74,04 iz, %34,46 dalga ve %46,50 renk hatası azalması var. Önceden açılmış [sekiz Harbor koşulunu](HARBOR30.md) eklemek, testlerin ağırlığını değiştirdi. %74,04 ile %70,82 farklı kapsamlarda ölçüldü.

| Grup | Merkez | Shuttle'a göre değişen RGB örneği | İyileşen geçiş | Kötüleşen geçiş | V3 sabitken yeni renk adımı |
|---|---:|---:|---:|---:|---:|
| [Duvar ve doku](evidence/pinion31_old.json) | 208.268 | 0 | 0 | 0 | 1.172 |
| [İki levha](evidence/pinion31_camera.json) | 78.132 | 0 | 0 | 0 | 5.391 |
| [Çift saçak](evidence/rb31a_score.json) | 135.776 | 3 | 3 | 0 | 2.796 |
| [Parlama ve gölge](evidence/fener31a_score.json) | 65.492 | 1 | 2 | 0 | 1.944 |
| [Kamera hareketi](evidence/harbor31a_score.json) | 125.412 | 11 | 11 | 0 | 6.043 |

Pinion ve Spindle dört seçim ölçüsünde eşit. [Önceden belirlenen sıra](SELECT31.md) Pinion'u seçti. Spindle, Shuttle'a göre 74 geçişi iyileştirdi, 57 geçişi kötüleştirdi ve altı temiz örneği değiştirdi. Capstan, en yüksek piksel hatasını 747'ye indirdi ancak ikinci ağın basamak sahnesinde karşıt yöndeki levhalarda ortalama kayba ve toplam 1.406 ek sıçramaya yol açtı.

## Doğrulama ve bir sonraki sınav

- Yeni 768 + 1.152 + 1.536 + 1.280 + 1.792 = 6.528 yazılımsal Vulkan karesi. İlk grupta saklı V3, diğer gruplarda tekrar yürütülen ve önceki V3'le bayt bayt eşleşen kontrol. Aynı kaynak ve iki derleme özeti. [Betik](review31.py) ham kayıtlardaki tüm geçiş enerjileriyle puanları eşler.
- [Pinion](evidence/pinion31cost.json) ve [Shuttle](evidence/shuttle28cost.json) kayıtlarının optimize edilmiş SPIR-V sayımları V3, Shuttle ve Pinion için aynı 674 görüntü okuması, 131 yazma ve 15 bariyer gösteriyor. Aritmetik komut sayıları 10.754, 11.653 ve 11.658. Bunlar gerçek GPU süresi, kare hızı veya gecikme ölçümü değildir.
- [Hareket rehberi sınavında](DRIFT30.md) yalnız Pinion ve 11 kontrol yer alıyor. [Sabit yöntem listesi](evidence/drift31_methods.json) seçimle birlikte 3a5f60b kaydına girdi. Ardından [girdi](evidence/drift31_input.json) ve [hazırlık](evidence/drift31_prepared.json) denetlendi. Bu tablolara Drift'ten hiçbir ölçüm eklenmedi.
- [NVIDIA panellerinin duyarlılık çalışması](REFSCOPE30.md) kayıtlı eski panellerle sınırlı. Pinion'un aynı sahnede gerçek NVIDIA yakınlığı, fiziksel RX 9070 XT, kare süreleri, giriş gecikmesi ve uzun süreli kararlılık açık kalıyor. 2,00 ve 1,00'a geçilmedi.

```bash
source /workspace/scratch/env.sh
python3 -B -m unittest test_pinion31 test_review31
python3 -B review31.py /workspace/scratch --first44
python3 -B review31.py /workspace/scratch
```
