# Sade V4 · 34. tur · 3,00

**Koyu zeminde frenleme sırasında üç yöntemin hareket hatası da V3'ün altına indi. Aynı anda yeni renk sıçramaları arttı.** Tiller, 46.752 koyu geçişte V3'e göre toplam hata enerjisini %27,77 azalttı. Heddle’a göre 485 sıçramayı giderirken 2.433 yeni sıçrama üretti. Bu grup stabil test paketi için yeterli değil. V3 kullanımda kalıyor.

[Ön kayıt](RUDDER34-PLAN.md) · [Uygulama](rudder34.py) · [İlk 44](evidence/rudder34_44.json) · [Aynı 52 koşul](evidence/rudder34_review.json) · [Fren denetimi](BRAKECHECK34.md) · [Ham sayılar](evidence/rudder34brake.json)

## Kamera freni

| Program | Frenin tümünde enerji | Frenin tümünde sıçrama | Koyu zeminde enerji | Koyu zeminde sıçrama | Koyuda giden / yeni¹ |
|---|---:|---:|---:|---:|---:|
| V3 | 478.930 | — | 219.380 | — | — |
| Heddle | 391.257 | 2.025 | 228.419 | 1.837 | — |
| Rudder | 262.570 | 4.050 | 160.492 | 3.864 | 469 / 2.496 |
| Skeg | 361.750 | 3.375 | 198.912 | 3.187 | 287 / 1.637 |
| Tiller | 320.861 | 3.977 | 158.461 | 3.785 | 485 / 2.433 |

¹ Heddle’a göre aynı konumda. Tam fren 75.416 adım, koyu ve iki uçta da girdi RGB değeri aynı olan alt küme 46.752 adım. Enerji örtücülü görüntüyle kendi örtücüsüz eşi arasındaki RGB farkının değişiminin kareleri toplamı, kod². Renk sıçraması için ayrı payda kullanılıyor. V3'te örtücülü R−G ve B−G aynı kalan adımların sayısı 18.756 ve 11.540. Her iki bileşenden herhangi birinin bir kodu aşması bir sıçramadır. Heddle'da 1.837 koyu olayın 1.232'sinde, Tiller’da 3.785 olayın 2.760’ında temiz eş de bir kodu aşıyor. Bu olaylar elenmedi. Sadece örtücüsüz eşe göre hareket hatasını azaltmak, olay görüntüsünde istenen kararlılığı tek başına sağlamıyor.

[Önceki tanı](BRAKEPROBE33.md) ikinci ağda gölge 24 Hz ve dünya (68,107) konumunda doğru merkez tahminini yüzey kestiriminin bozduğunu saptamıştı. Üç yeni programda ilk hareket hatası 9’dan 0’a indi, fakat olaylı renk sıçraması sürdü. Komşu (69,108) konumunda ise renk sıçraması giderildi ama hareket hatası 11’den 26’ya çıktı. V3 her iki konumda 10. Çıktı 4. karede her iki noktada da (0,10,9) yerine (2,8,8) oldu. Sonraki 5. karede (0,9,8) kaldı.

## Beş geliştirme grubu

| Yöntem | İz azalması | Dalga azalması | Renk hatası azalması | Sıçrama | Taşma | Heddle’a göre daha iyi / kötü geçiş |
|---|---:|---:|---:|---:|---:|---:|
| Heddle | %71,096 | %31,505 | %43,834 | 17.188 | 5.606 | — |
| Rudder | %71,869 | %32,877 | %44,252 | 18.945 | 4.397 | 40.097 / 15.974 |
| Skeg | %71,266 | %31,680 | %44,045 | 18.084 | 4.533 | 6.152 / 591 |
| Tiller | %71,425 | %31,946 | %44,210 | 18.658 | 4.502 | 15.720 / 2.981 |

V3’e göre iz MAE, dalga RMS ve karşıt renk RMS düşüşü. Koyu fren tablosundaki enerji yüzdesi ile RMS yüzdesini ayırın. 52 koşulun hiçbirinde yöntemlerden birinin üç hata ortalamasından biri V3’ten yüksek değildi. İlk 44 koşulda Heddle'a göre hareket enerjisi değişen geçiş yok. Temiz eşlerde RGB8 değişimi yok. 3.065.400 geçişte V3’ten daha yüksek hata veren adım sayısı Rudder 262.798, Skeg 272.058, Tiller 267.389. Her üçünde tek piksel tepesi hâlâ 1.445. Aynı konumda V3 30. [Axle’ın](PAWL33.md) kazancını bu satırlara eklemedik.

[Statik aritmetik sayımları](evidence/rudder34cost.json) V3 10.754, Heddle 12.047, Rudder 12.047, Skeg 12.048 ve Tiller 12.047. Görüntü okuma 674, yazma 131, bariyer 15. Rudder’ın Heddle’a göre dal sayısı 1.950’den 1.953’e çıktı. 6.528 yeni yazılımsal Vulkan karesi var. Gerçek NVIDIA kıyası, RX 9070 XT üzerinde FPS, gecikme, takılma ve kararlılık doğrulanmadı. 2,00 ve 1,00'a geçilmedi.

## Karar

[Bağımsız Drift ölçümünde](DRIFT34.md) tek aday Pinion idi. Sonraki [Cut sınavı](CUT33-PLAN.md) ayrı. [Sabit seçimin](SELECT34.md) ilk dört sütununda Pawl ile Ratchet eşit. Ön kayıt sırasıyla [Pawl](evidence/selection34.json) seçildi. İlk sahne üretiminden önce V3, Pinion, Heddle ve Pawl [yöntem listesi](evidence/cut34_methods.json) ile 825c7e8 kaydına girdi. Bu, yayın kararı veya 52 koşulda en iyi ortalama ilanı değildir. [35. tur](MAST35-PLAN.md) farklı bölgelerdeki hesapları tek derlemeyle yeniden sınar.

```bash
source /workspace/scratch/env.sh
python3 -B -m unittest test_rudder34 test_review33 test_select34 test_brakecheck34
python3 -B review34.py /workspace/scratch --first44
python3 -B review34.py /workspace/scratch
python3 -B brakecheck34.py --add 33a 34a
python3 -B select34.py /workspace/scratch
```
