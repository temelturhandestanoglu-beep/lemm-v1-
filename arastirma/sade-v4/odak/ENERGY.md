# Son çıkışta efekt gücü · 3,00

**Jointfit’in dört adayında da ek değişim, eğitim görüntülerinde çıkış sınırlamasından sonra 1,94 kodun altına indi.** Değerlendirmede dördünün de genel etkisi V3’ten daha büyüktü. Hiçbiri iki hedefin genel hatasını aynı anda düşürmedi.

## Ölçüm

[Betik](energy.py), [sabit görüntü deneyinin](STILLS.md) aynı dokuz JPEG dosyasını CPU’da NumPy ile işler. Bunlar tek Witcher 3 sahnesinin Standard, Natural ve Cinematic stilleri. Her stilde 8 × 16 eşit bölgenin 108 × 108 piksellik merkezleri kullanıldı. Sıfırdan başlayan satır ve sütunla `(sütun + 2 × satır) % 4` değeri 0 olan 96 bölge eğitimde, diğer 288 bölge değerlendirmede. Aynı konumun bütün stilleri aynı tarafta kaldı. Kapsam bu tek sahnenin sabit görüntüleriyle sınırlıdır.

X giriş, P birinci ve Q ikinci geçiştir. Y, her yöntemin kendi sınırlandırması sonrası kayan noktalı RGB çıkışıdır. N1 ve N3, bağımsız bir ve üç geçişli referans panelleridir. Sonuçlara yeni FP16 veya RGB8 yuvarlaması uygulanmadı. Jointfit adayları yalnız X, P ve Q aldı. V3 çıkışı ve referanslar karşılaştırmada kullanıldı. [Ağırlıklar](evidence/jointweights.json) sabit tutuldu. Betik katsayı çözmez ve değerlendirme verisini eğitime aktarmaz.

Her uzaklık için kanal farkı 255 ile çarpıldı. Bütün RGB kanalları ve pikseller üzerinde karelerin ortalamasının karekökü alındı. Bölge ağırlıkları eşit. **RMS(Y−X)** toplam değişim, **RMS(Y−Q)** ikinci geçişten sonraki ek değişimdir. Bunların büyüklüğü değişimin yönünü veya görsel doğruluğunu vermez. **RMS(Y−N3)** ve **RMS(Y−N1)** hedef hatalarıdır. Daha az değişimi başlı başına başarı saymadık.

## Değerlendirme · 288 bölge

İlk dört sayı RMS, son üçü V3’e karşı bölge sayısıdır. X ve Q sütunlarında azalma, karşılık gelen görüntüye uzaklığın azaldığını belirtir.

| Yöntem | Y−X | Y−Q | Y−N3 | Y−N1 | X azalan | Q azalan | N3 gerileyen |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3 | 14,341154 | 1,826603 | 4,058750 | 7,610320 | 0 | 0 | 0 |
| Shield | 15,596594 | 2,964442 | 3,522031 | 8,771646 | 31 | 9 | 104 |
| Track | 15,624846 | 3,167367 | 3,524598 | 8,890947 | 102 | 112 | 132 |
| Settle | 15,916175 | 3,330487 | 3,353877 | 9,152767 | 8 | 23 | 70 |
| Combined | 16,240627 | 3,599935 | 3,384562 | 9,398078 | 2 | 7 | 84 |
| Plane | 14,416346 | 1,968528 | 4,095305 | 7,606269 | 167 | 127 | 218 |
| Facet | 14,482120 | 2,023941 | 4,040277 | 7,669925 | 187 | 146 | 180 |
| Rivet | 14,518957 | 2,042425 | 4,035059 | 7,696016 | 193 | 156 | 185 |
| Relief | 14,561788 | 2,039069 | 4,091759 | 7,693735 | 194 | 153 | 195 |

Facet ve Rivet’in genel N3 hatası sırasıyla 0,018474 ve 0,023691 kod azaldı. Ancak N1 hatası sırasıyla 0,059605 ve 0,085696 kod arttı. N3 hatası ile Q’ya göre ek değişimin birlikte azaldığı bölge sayısı Facet’te 17, Rivet’te 16. Plane’in N1 kazancı 0,004051 kodla sınırlı kaldı ve N3 hatası 0,036554 kod arttı.

Etkideki bölgesel azalma ile genel artış bir arada görülebiliyor. Örneğin Rivet 193 bölgede V3’ten daha az toplam değişim üretirken genel RMS(Y−X) 0,177803 kod arttı. RMS, büyük farkları daha fazla ağırlıklandırır.

### Stil bazında V3’e göre farklar

Her stil için 96 değerlendirme bölgesi var. Değerler adayın RMS ölçüsünden V3’ün RMS ölçüsü çıkarılarak hesaplandı. Küçük farklar da gösterildi.

| Stil | Yöntem | Δ(Y−X) | Δ(Y−Q) | Δ(Y−N3) | Δ(Y−N1) |
|---|---|---:|---:|---:|---:|
| Standard | Plane | +0,193643 | +0,242001 | +0,059339 | +0,085501 |
| Standard | Facet | +0,192784 | +0,222096 | −0,028707 | +0,090733 |
| Standard | Rivet | +0,213836 | +0,225641 | −0,022071 | +0,094689 |
| Standard | Relief | +0,224767 | +0,201097 | +0,087406 | +0,049439 |
| Natural | Plane | +0,020780 | +0,046241 | +0,039860 | −0,046636 |
| Natural | Facet | +0,032191 | +0,088378 | +0,004312 | −0,025347 |
| Natural | Rivet | +0,069584 | +0,110267 | −0,045848 | +0,012269 |
| Natural | Relief | +0,098813 | +0,105577 | −0,010248 | +0,009940 |
| Cinematic | Plane | +0,005528 | +0,131550 | +0,001664 | −0,060427 |
| Cinematic | Facet | +0,193733 | +0,281243 | −0,032513 | +0,113895 |
| Cinematic | Rivet | +0,246347 | +0,311801 | −0,000015 | +0,152781 |
| Cinematic | Relief | +0,335165 | +0,331052 | +0,009644 | +0,198016 |

## Eğitim · 96 bölge

| Yöntem | Y−X | Y−Q | Y−N3 | Y−N1 |
|---|---:|---:|---:|---:|
| V3 | 13,954072 | 1,803354 | 3,885202 | 7,473427 |
| Shield | 15,101774 | 2,848341 | 3,430861 | 8,534282 |
| Track | 15,092279 | 3,008067 | 3,447845 | 8,615953 |
| Settle | 15,424994 | 3,203720 | 3,279272 | 8,910886 |
| Combined | 15,750760 | 3,477702 | 3,283962 | 9,164577 |
| Plane | 14,023748 | 1,926218 | 3,946360 | 7,452995 |
| Facet | 14,028531 | 1,933528 | 3,921217 | 7,458107 |
| Rivet | 14,028723 | 1,934333 | 3,930215 | 7,457718 |
| Relief | 14,070724 | 1,936962 | 3,983552 | 7,459138 |

[Çözücü](jointsolve.py) doğrusal hesapta RMS(Y−X) ≥ 14,03, RMS(Y−Q) ≥ 1,94 ve RMS(Y−N1) ≤ 7,46 koşullarını kullandı. Sınırlama öncesi değerler kayıtlı katsayı çözümüyle eşleşti. Aşağıdaki karşılaştırmada eşikler aynen korundu.

| Yöntem | Y−X önce | Y−X sonra | Y−Q önce | Y−Q sonra | Y−N1 sonra |
|---|---:|---:|---:|---:|---:|
| Plane | 14,030761 | 14,023748 | 1,940216 | 1,926218 | 7,452995 |
| Facet | 14,030557 | 14,028531 | 1,940170 | 1,933528 | 7,458107 |
| Rivet | 14,030490 | 14,028723 | 1,940087 | 1,934333 | 7,457718 |
| Relief | 14,071785 | 14,070724 | 1,940086 | 1,936962 | 7,459138 |

Son çıkışta X alt sınırını yalnız Relief korudu. Q alt sınırını hiçbir aday korumadı. Dördünde de N1 hatası 7,46’nın altında kaldı. Bu koşullar eğitim kümesinin tümü için tanımlandı. Kayıttaki `training_bounds` alanı aynı eşikleri değerlendirme kümesinde de bilgi için gösterir. Sonuçları olduğu gibi kaydettik, yeni bir kabul kuralı eklemedik.

## Kayıt ve tekrar

[Çıktı](evidence/energy.json) içinde `fit` ve `test` eğitim ve değerlendirme kümeleridir. Her birinde `all` genel, `styles` stil bazında sonuçları taşır. `groups` altında 32 elemanlı her `scores` dizisi aynı sıradaki `ids` ile eşlenir. Bölge numarası `16 × satır + sütun`. `X`, `Q`, `N3`, `N1` alanları Y’nin ilgili görüntüye uzaklığıdır. Bu dört isimle kaydedilen ek satırlar görüntülerin kendi aralarındaki uzaklıklardır. `_linear` satırları yalnız sınırlama öncesi teşhis içindir.

`delta_V3` aday eksi V3’tür. `paired` her bölgeyi aynı stildeki V3 ile kıyaslar. En küçük ve büyük farklar ile ham azalma ve artış sayıları ek bir eşik uygulanmadan saklanır. `N3_worse` mevcut deneyin bölge başına ortalama kare hatada 10⁻⁹ toleransını aynen kullanır. `N3_lower_and_Q_lower` ek değişim ve hedef hatasının aynı anda azaldığı bölge sayısıdır. Birlikte azalma, neden sonuç ilişkisini kanıtlamaz.

[Özgün girişleri](HOW.md) hazırladıktan sonra depo kökünden çalıştırın.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B arastirma/sade-v4/odak/energy.py "${JPEG_DIR:-/workspace/scratch/data}"
```

Betik kaynakların işlem boyunca aynı kaldığını ve JPEG dosyalarının SHA-256 özetlerini denetler. Ayrıca bölge kimliklerinin doğru kümeye ait olduğunu doğrular. Beş karşılaştırma yönteminin N3 ve N1 sonuçları eski kayıtlara, dört doğrusal yöntemin eğitim RMS değerleri [katsayı kaydına](evidence/jointweights.json) uymalıdır. Başarılı tekrar yalnız `evidence/energy.json` dosyasını yeniler.
