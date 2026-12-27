# İlk açık iki kare · Gözlem ağırlığı

**Variance koyu dokudaki izi, dalgalanmayı ve renk hatasını iki vekil ağda da azalttı. Düz 60 koşulunda dalgalanma ilk ağda %95,43, ikinci ağda %46,08 arttı. V3 kullanımda kalacak.**

[Ön kayıt](PAIRWEIGHT-PLAN.md) 743decb · [Bağımsız denklem kontrolü ve düzeltme](PAIRWEIGHT-ERRATUM.md) 71e1cd5 · Model `pairweight.py` · [Veri](evidence/weightstats.json) · [Komut sayımları](evidence/responsecost.json)

## Karşılaştırma

Kuvvet 3,00. İki vekil ağda 384 × 216 yapay girişler. Her olayda aynı yöntemin karaktersiz veya ışık olaysız eşi kullanıldı. V3, önceki kayıttan alınan sabit kontrol. Plum karşılaştırma amacıyla yeniden çalıştı ve önceki örnekleriyle birebir eşleşti. Yeni üç hesap Constant, Residual ve Variance aynı denklemi kullanıyor. Constant ikinci gözlem için 1/2 ağırlık alıyor. Residual uyuşmazlığa göre, Variance ek olarak yerel enerjinin belirsizliğine göre ağırlık hesaplıyor. İlk formülde eksik olan köşegen terimi, herhangi bir Vulkan çalışması başlamadan önce düzeltildi. Aynı eşiklerle 16.384 girdide bağımsız doğrusal çözüme karşı test edildi.

Aşağıdaki iz mutlak kod ortalaması, dalgalanma eşli hatanın ardışık değişim RMS değeri. Renk iki kanal farkındaki hatanın RMS değeri. Üçünde de düşük değer iyi. Her satır yalnız Variance ve V3 içindir. Diğer sonuçlar ayrı ham kayıt ve CSV içindedir.

| Ağ ve olay | V3 iz | İz | V3 dalga | Dalga | V3 renk | Renk |
|---|---:|---:|---:|---:|---:|---:|
| İlk düz 30 | 0,12428 | 0,06600 | 0,19408 | 0,27209 | 0,43177 | 0,43380 |
| İlk düz 60 | 0,15399 | 0,06757 | 0,13852 | 0,27071 | 0,48119 | 0,43499 |
| İlk doku 30 | 0,89595 | 0,13776 | 0,60980 | 0,39363 | 0,82776 | 0,42221 |
| İlk aydınlanma | 0,91545 | 0,20144 | 1,33713 | 0,70838 | 1,53725 | 0,58886 |
| İkinci düz 30 | 0,07636 | 0,04794 | 0,25309 | 0,21977 | 0,36910 | 0,28497 |
| İkinci düz 60 | 0,05667 | 0,07822 | 0,20415 | 0,29821 | 0,31424 | 0,36246 |
| İkinci doku 30 | 0,72260 | 0,20298 | 0,65703 | 0,58864 | 1,11362 | 0,88637 |
| İkinci aydınlanma | 0,68943 | 0,16333 | 1,08839 | 0,60002 | 1,86960 | 0,73058 |

## Yerel kayıplar

- İlk ağda koyu dokuda iz %84,62 ve dalgalanma %35,45 azaldı. İkinci ağda aynı iki azalma %71,91 ve %10,41. İkinci ağın doku sahnesinde (82, 76) merkezli 5 × 5 alanda, 3. karedeki renk hata enerjisi 424'ten 951 kod kareye çıktı. Ortalama kazanç, bu +527 kaybı açıklamıyor.
- İkinci ağın düz 60 koşulunda 4.746 merkez var. İlk altı yaşın ortalama mutlak hata dizisi 0,29239 → 0,17678 → 0,00014 → 0 → 0 → 0. İlk iki yaş toplam hatanın %99,97’sini oluşturdu. (45, 79) çevresindeki 5 × 5 alanda ikinci açık yaşa geçerken V3 zamansal hata enerjisi 0, Variance 40. 25 merkezde de güven sıfırdan pozitif değere geçti. Geçerli geçmiş hâlâ oluşmamıştı.
- İkinci ağda doku üzerindeki erken komşu farklarının olaysız eşe göre bağıl hatası V3’te 0,28609, Plum’da 0,25214, Variance’ta 0,26230. Geç durumda sırasıyla 0,20253, 0,12465 ve 0,07342. İki komşu aynı anda ve aynı yaşta açıldığında yönlü fark hesabına girdi. Olaysız işlenmiş eşe yakın olmak ham görüntüye göre ayrıntının korunduğunu tek başına kanıtlamıyor.

## Maliyet ve kapsam

Tam gösterim modülünde performans için derlenmiş SPIR-V sayımında V3 10.754, Plum 11.161, Constant 11.183, Residual 11.188, Variance 11.192 matematik komutu. Variance'ın farkı V3’e göre +%4,07. 674 görüntü okuması, 131 yazma ve 15 bariyer sayıları değişmedi. Statik komut sayımı sürücü zamanlaması, gerçek GPU süresi, FPS, gecikme veya kare sürelerinin dağılımı hakkında sonuç vermez.

Bu çalışma 768 ek yerel yazılımsal Vulkan karesi içerir. Önceki dört yerel çalışma ve GitHub CI’dan ayrı tutuldu. Bu yöntem 23. serideki Plum’dan farklıdır. Plum'ın NVIDIA ölçümleri Variance'a aktarılamaz. Hareketli NVIDIA referansı, farklı oyunlarda görüntü kalitesi, uzun süreli fiziksel GPU kararlılığı ve RX 9070 XT ölçümleri yok. Ayrılmış Returnlight sahnesinde hiçbir aday çalıştırılmadı. 2,00 ve 1,00 geliştirmesi başlamadı.

## Sonraki soru

Erken durumda birbirine benzer görünen piksellerin farklı doğru katkılar gerektirip gerektirmediği ölçülmeli. Düz 60'taki ilk iki yaşın hata payı bu yüzden önemli. Aynı gözlemlerde zıt hedefler bulunursa, yalnız güven katsayısını değiştirmek yerine hesapta eksik olan bilgi belirlenmeli. [Kayıtların bağımsız kontrolü](WALLREADER.md) yalnız NumPy gerektirir.
