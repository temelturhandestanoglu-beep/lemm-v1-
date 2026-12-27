# 18. seri · Yanlış yüzey hangi veriden anlaşılabilir?

**Görüntü farkı, önceki iki katkının uyuşmazlığından daha ayırt edici.** Doğru ve gecikmiş hareket vektörlerini aynı 9.856 noktada karşılaştırınca görüntü farkı 8.188 noktada yanlış örneklemeye daha yüksek puan verdi. Mica’nın katsayısı 7.356 noktada yükseldi. Bu bir sıralama testi. İz veya renk hatasının azalacağını tek başına göstermiyor.

## Fikir ve sınırları

Schied, Peters ve Dachsbacher’in [HPG 2018 çalışması](https://momentsingraphics.de/HPG2018.html) ([DOI](https://doi.org/10.1145/3233301)), aynı örnek dizisini kullanıp önceki yüzeylerin gölgelendirmesini seyrek noktalarda yeniden hesaplayarak aydınlatma değişimini ayırıyor. [NVIDIA NRD, History confidence](https://github.com/NVIDIA-RTX/NRD#history-confidence) belgesinde de saklanan ışınım, önceki kareye ait yüzey ve rastgele sayı tohumu kullanılarak yeniden hesaplanan ışınımla karşılaştırılıyor. İncelenen README’nin Git nesnesi `725181d543f9b53ce19deaa2e58a78031282472e`. NRD bir gürültü giderici. Bu bilgiler, NVIDIA referans görüntülerini üreten özel işlemin algoritmasını açıklamıyor.

Sade’nin bu deneyinde aynı yüzeyi yeniden gölgelendiren bir işleyici yok. Gölge değişimi tek başına renk farkı üretebilir. Eş renkli başka bir yüzey de renk farkını küçük tutabilir. Bu nedenle aşağıdaki ölçüm geçmişe farklı bir yüzeyin karışmasını test ediyor. Yüzeyin kendi ışığının değişmesi ayrı bir olay.

## Deney

[Betik](confidence.py) 17. seride dondurulan [Driftwall](DRIFTWALL.md) sahnesini yeniden kullanır. Bu sahne artık 18. seri için bilinen veri. Hiçbir aday, katsayı veya karar eşiği seçilmedi. 32 koşulun her birinde yeniden üretilen ağ girişlerinin SHA-256 özeti kayıtla aynı olmalı. Yüzey kimlikleri yalnızca ölçüm maskelerinde kullanıldı.

Kısmi güvenli 203.168 örneğin 52.024’ünde hareket vektörüyle örneklenen önceki dört noktanın en az birinde başka bir yüzeyin sıfırdan büyük payı var. Geometri testinde 10⁻¹⁰ sayısal pay korundu. AUC, rastgele bir yanlış ve bir doğru örneği karşılaştırırken yanlış örneğin daha yüksek puan alma olasılığıdır. Eşitlik yarım sayılır. 0,5 rastgele sıralama düzeyidir. Koşul ortalaması her koşula eşit ağırlık verir. Son sütunda yalnız gecikmiş vektörün hatalı olduğu aynı noktalar birebir eşleştirildi. Yinelenen bölgeler istatistiksel olarak bağımsız sayılmadı.

| Puan | Birleşik AUC | Koşul ort. | En düşük | Eşlenik |
|---|---:|---:|---:|---:|
| Eksik ağırlık | 0,49588 | 0,49493 | 0,47686 | 0,50000 |
| Mica ret ağırlığı | 0,56480 | 0,56405 | 0,51998 | 0,75036 |
| Shale ret ağırlığı | 0,54840 | 0,54717 | 0,47483 | 0,70044 |
| Aynı fazdaki eski katkı farkı | 0,55701 | 0,55676 | 0,47823 | 0,52633 |
| Hareketle taşınan önceki girdiyle RGB farkı | 0,70020 | 0,70107 | 0,62482 | 0,83076 |
| Shale kalıntısının güvene oranı | 0,57559 | 0,57785 | 0,47590 | 0,70409 |

c güven, f güncel katkı. Aynı faz puanı ‖f−past/c‖². Bölme yalnız mevcut adımın zayıflatmasını kaldırır. Geçmiş daha önce de zayıflamış olabilir. Görüntü puanı ‖X−warp(Xönceki)‖². Son puan, [karşı katkı](SUPPORT-PLAN.md) eşitliğindeki öğrenilmiş e ile ‖e/c‖². Puanların hiçbiri çıktı görüntüsünü veya V3’ü kullanmıyor.

| Sabit güven | Mica | Shale | Aynı faz | Görüntü farkı |
|---|---:|---:|---:|---:|
| ⅛ | 0,56518 | 0,54453 | 0,55030 | 0,68801 |
| ⅜ | 0,58824 | 0,57300 | 0,58091 | 0,70289 |
| ⅝ | 0,58760 | 0,57772 | 0,55898 | 0,70118 |
| ⅞ | 0,58463 | 0,57914 | 0,53804 | 0,70846 |

[Ham ölçümler](evidence/confidence.json) · [Sıralama testleri](test_confidence.py)

Mevcut `v4_change` yalnız çok yavaş harekette aynı koordinattaki görüntü farkını kullanıyor. Buradaki işlemci deneyi önceki görüntüyü hareketle taşıyor. Hızlı harekette yeni okuma veya bariyer eklemeden aynı bilginin kullanılıp kullanılamayacağı ayrı incelenmeli. Aynı anda renk adımlarını sınırlamak gerekiyor. Önceki modelin düzeltmesi, g = ½ ve büyük uyuşmazlıkta neredeyse tüm kalıntıyı çıkarabiliyor. Bu sınırda düzeltilen karşı katkı yaklaşık p oluyor. P bir kod değiştiğinde doğrudan p = f kopyası, sabit Q’dan bağımsız bir renk tepkisi üretebiliyor. Bir sonraki deneyde düzeltmenin renk farkına etkisi ve ortak parlaklığa etkisi ayrı incelenmeli.
