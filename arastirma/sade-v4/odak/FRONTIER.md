# 3,00 · N3 hatasının matematiksel alt sınırı

**288 değerlendirme bölgesinde N3 hatası serbest RGB uzayında en az 2,781650 kod.** V3’ün 4,058750 kodluk hatasına göre olası azalma en çok %31,47. Bu sonuç, N1 hatasının artmaması ve iki etki ölçüsünün de azalmaması koşuluyla geçerli. Üç koşul birlikte sağlanabiliyor. V3 buna doğrudan bir örnek.

Serbest uzayın en iyi noktasındaki 10.077.696 kanalın 53.112’si sıfırın altında, biri 255’in üstünde. Bu nedenle **2,781650 gerçek görüntüde elde edilmiş bir sonuç olarak kullanılamaz.** Kanalları kırpmak üç kısıtın birden korunacağını garanti etmiyor. Hedeflere erişimi olmayan bir kestiricinin bu sınıra ne kadar yaklaşabileceği açık.

## Kısıtların ayrı etkisi

X giriş, P ilk AMD çıktısı, Q ikinci AMD çıktısı. N1 ve N3 sırasıyla ilk ve üçüncü NVIDIA çıktıları. Her bölümün RGB kanalları tek bir uzun vektörde ele alındı. Uzaklık, bileşen farklarının kareli ortalamasının karekökü. Birim 8 bit kod. Her bölümde yalnız o bölümün V3 değerleriyle karşılaştırıyoruz.

- N1 hatası için `RMS(Y − N1) ≤ RMS(V3 − N1)`.
- Toplam etki için `RMS(Y − X) ≥ RMS(V3 − X)`.
- Üçüncü aşamanın katkısı için `RMS(Y − Q) ≥ RMS(V3 − Q)`.

| N3 hatası | Eğitim · 96 | Değerlendirme · 288 |
| --- | ---: | ---: |
| V3 ölçümü | 3,885202 | 4,058750 |
| Yalnız N1 sınırı | 2,523444 | 2,755665 |
| N1 ve toplam etki | 2,545484 | 2,781650 |
| N1 ve üçüncü katkı | 2,523444 | 2,755665 |
| Üç koşul birlikte | 2,545484 | 2,781650 |

Her iki bölümün en iyi noktasında N1 hatası ile toplam etki, V3’ün değerlerine eşit. Üçüncü katkı alt sınırın üzerinde kaldığından bu iki bölümde üçüncü koşulu eklemek en düşük N3 hatasını değiştirmiyor.

| Bölüm | N1 üst sınırı | Toplam etki alt sınırı | Üçüncü katkı alt sınırı | Serbest çözümde üçüncü katkı |
| --- | ---: | ---: | ---: | ---: |
| Eğitim | 7,473427 | 13,954072 | 1,803354 | 2,742368 |
| Değerlendirme | 7,610320 | 14,341154 | 1,826603 | 2,738311 |

**Tüm bölgelerin ortak RMS değeri tek tek bölgeleri korumaz.** Üç koşulu her stilde o stilin V3 ölçüleriyle ayrı ayrı uygularsak daha güçlü bir sınır elde ediyoruz. Aşağıdaki son satır üç stilin eşit büyüklükteki bölümlerine ait en küçük hataların kareli ortalamasının kareköküdür.

| Stil | Eğitim sınırı | Değerlendirme sınırı |
| --- | ---: | ---: |
| Standard | 2,703801 | 3,266200 |
| Natural | 2,831800 | 2,849406 |
| Cinematic | 2,064724 | 2,154190 |
| Üç stil ayrı korunursa | 2,555564 | 2,794501 |

## Ölçülen karşılaştırmalar

Aşağıdaki değerler ayrılmış 288 bölgede doğrudan görüntü dizilerinden ölçüldü. Son sütun üç koşuldan hangilerinin sağlanmadığını gösteriyor. En yüksek etki veya en düşük N3 hatası tek başına yeterli değil.

| Çıktı Y | N1 hatası | N3 hatası | Toplam etki | Üçüncü katkı | İhlal |
| --- | ---: | ---: | ---: | ---: | --- |
| X | 7,496923 | 16,860583 | 0,000000 | 12,775828 | Toplam |
| P | 1,426892 | 10,398683 | 7,476168 | 5,951574 | Toplam |
| Q | 5,974581 | 5,126705 | 12,775828 | 0,000000 | Toplam ve üçüncü |
| N1 | 0,000000 | 10,365984 | 7,496923 | 5,974581 | Toplam |
| N3 | 10,365984 | 0,000000 | 16,860583 | 5,126705 | N1 |
| V3 | 7,610320 | 4,058750 | 14,341154 | 1,826603 | Yok |
| Shield | 8,771646 | 3,522031 | 15,596594 | 2,964442 | N1 |
| Track | 8,890947 | 3,524598 | 15,624846 | 3,167367 | N1 |
| Settle | 9,152767 | 3,353877 | 15,916175 | 3,330487 | N1 |
| Combined | 9,398078 | 3,384562 | 16,240627 | 3,599935 | N1 |

Shield, Track, Settle ve Combined her iki bölümde de toplam ve üçüncü katkı düzeylerini korurken N1 hata sınırını aştı. Eğitim bölümündeki tüm değerler, 12 grubun ölçüleri ve stil sonuçları [sayısal kayıtta](evidence/frontier.json) bulunuyor. Etki büyüklüğü doğru renk yönü, ayrıntı, yerel ışık dengesi veya hareket kararlılığı hakkında tek başına karar verdirmez. Bu sorular için [ayrıntı ve renk karşılaştırması](MATERIAL.md) ile hareket deneyleri ayrı kalıyor.

## Alt sınır nasıl doğrulandı?

İç çarpım, kanal çarpımlarının ortalaması olarak tanımlandı. Böylece norm RMS değerine eşit. Başlangıç noktası N3 olsun. Aranan vektör `u = Y − N3`, merkezler sırasıyla `cᵢ = N1 − N3, X − N3, Q − N3`. Merkezlerin iç çarpımlarını `Gᵢⱼ` ile, V3’ün üç karşılaştırma uzaklığını `rᵢ` ile gösterelim. İşaretler `s = (+1, −1, −1)`. Her kısıtın biçimi `sᵢ (‖u − cᵢ‖² − rᵢ²) ≤ 0`.

N1 kısıtı tek başına üçgen eşitsizliğiyle `max(0, ‖N3 − N1‖ − r₁)` alt sınırını verir. Diğer iki kısıt kürelerin dışında kalmayı gerektiriyor. [Betik](frontier.py) olası etkin küre alt kümelerini tarıyor. Etkin kürelerin merkezlerinin doğrusal birleşiminde katsayılar `a`, kare hata `t` için eşitlikler `2 G a = t 1 + diag(G) − r²` olur. Burada yalnız etkin satır ve sütunlar kullanılır. `t = aᵀ G a` yerine yazıldığında ikinci dereceden bir denklem kalır. Gerçek köklerden bütün kısıtları sağlayanlar sınanır.

Küresel alt sınırı ayrıca doğrulamak için negatif olmayan `λᵢ` çarpanları alınır. `zᵢ = λᵢ sᵢ` ve `k = 1 + Σ zᵢ > 0` iken uygun her noktada şu eşitsizlik geçerlidir.

```text
‖u‖² ≥ ‖u‖² + Σ zᵢ (‖u − cᵢ‖² − rᵢ²)
     ≥ Σ zᵢ (Gᵢᵢ − rᵢ²) − zᵀ G z / k
```

İlk adım uygunluk ve çarpanların işaretinden gelir. İkinci adımda kare tamamlanır. Sağ taraf yalnız üç merkez vektörünün Gram matrisini ve yarıçapları kullanır. Böylece etkin küre taramasının başka bir noktayı atlamış olması da sonucu değiştiremez. Uygun bir noktanın hatası alt sınıra eşitse daha düşük bir hata mümkün değildir.

| Bölüm | λ N1 | λ toplam | λ üçüncü | Kare hata alt sınırı |
| --- | ---: | ---: | ---: | ---: |
| Eğitim | 0,4957659401 | 0,0896038109 | 0 | 6,4794894040 |
| Değerlendirme | 0,5379244710 | 0,0989036474 | 0 | 7,7375782642 |

Tam duyarlıklı sayılarla iki bölümde de uygun nokta ile alt sınır arasındaki mutlak fark 10⁻¹³ kod² altında. Bu bir kayan nokta doğrulamasıdır. Kare tamamlama adımında `k > 0` olduğu için eşitlik noktası tektir. Eğitimde 3.359.232 kanalın 10.158’i sıfırın altında, ikisi 255’in üstünde çıktı. Değerlendirmedeki gibi burada da serbest çözüm geçerli kanal aralığının dışına taşıyor.

## Tekrar ve denetimler

[Özgün okuma ve bölge ayrımı](stills.py) dokuz JPEG’in özetlerini kontrol eder. Her stilde grup 0 eğitim, gruplar 1–3 değerlendirme için kullanıldı. Her grupta 32 adet 108 × 108 bölge var. Kısıtlar birbirinden bağımsız iki bölüm için ayrı hesaplandı. Örnekler tek sahnenin üç stilinden geliyor.

- Sekiz yapay örnekte etkin kısıtların tüm olası alt kümeleri sınandı. Gram matrisindeki uzaklıklar doğrudan RGB farklarıyla doğrulandı.
- Q, V3, Shield, Track, Settle ve Combined’ın N1 ve N3 hataları 12 grubun her birinde önceki kayıtlarla karşılaştırıldı. İkil eşitsizlik uygun olmayanlar dahil ölçülen bütün çıktılarda kontrol edildi.
- Serbest çözümün dört uzaklığı görüntüler ikinci kez okunarak kanal düzeyinde yeniden hesaplandı. Karşılaştırma toleransı 10⁻⁹. Çözüm görüntüsü saklanmadı. Hedefler, V3 ve bu denetimin katsayıları aday hesaplarına veya eğitime aktarılmadı.

Odak dizininde Python 3, NumPy ve Pillow ile tek CPU iş parçacığında çalıştırın. `DATA` dokuz kaynak JPEG’in dizinidir.

```sh
python3 -B frontier.py "$DATA"
python3 -B frontier.py --check
```

İkinci komut JPEG okumadan kaynak özetlerini, yapay örnekleri ve kayıtlı ölçülerden yeniden hesaplanan sınırları doğrular. Kanal aralığının dışına çıkan örnekleri yeniden saymak için ilk komut gerekir.
