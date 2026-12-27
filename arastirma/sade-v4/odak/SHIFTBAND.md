# Ortak parlaklık adımını renk yönüne göre sınırlama

[Ön kayıt](SHIFTBAND-PLAN.md) · [Uygulama](shiftband.py) · [Temel doğrulamalar](test_shiftband.py) · [Bütün denemeler](evidence/shiftband.json)

**Sekiz çözümden yalnızca ceza ağırlığı sıfır olan 16 terimli yol 105 eğitim koşulunu karşıladı.** Daha yüksek ağırlık, ortak koddaki büyük değişimleri düşürdü. Ancak RGB sınırları ve FP16 üzerinden geçen gerçek ölçümde çok sayıda sıçrama kaldı.

## Hesap

X sabit. P veya Q aynı kanalda bir kod artıyor. Ters yönde P artarken Q bir kod azalıyor. Altı renk eğimi Hazel’dan sabit. Tamsayı vektör c = yuvarla(Q+f(P−X)) ve bir kanaldaki adımı d, parlaklık katsayılarından bağımsız. Sürekli parlaklık katkısı g ve çıkışa eklenen sıfır ortalamalı renk katkısı için en yakın ortak kayma, h = ortalama(Q−c)+g değerinin yuvarlanmasıyla elde edilir. [Adım türetimi](BOUGHJAC.md) her başlangıç kesrinde RGB sıçraması olmaması için iki koşul veriyor.

- u = Δg+(ΔQ−d)/3. Burada ΔQ tek kanaldaki işaretli adım.
- |u| ≤ 1 ve |u+d| ≤ 1. İzinli aralık dışına çıkan u değerlerinin aralığa uzaklıklarının kare ortalaması en kötü eğitim koşuluna ekleniyor.

Sabit renk terimlerinin katkısı mevcut 15 karesel biçime açıkça yerleştirildi. 4.096 yapay merkezin üç kanalında üç harekete ait 36.864 satır, katsayı seçimi için kullanıldı. Izgara 1/8192. Her eğitim denemesinde üç stilin 96 bölgesinde saklama adımları da ölçüldü. Bir sonraki çözümde her koşulun taşıma ve saklamadan doğan en büyük kaybı hesaba katıldı. Birden çok denemede son sonuç kullanıldı. En fazla dört tur çalışıldı.

## Ayrılmış sentetik hareketler

Her yönde 8.192 merkez × üç kanal = 24.576 adım. V3 sabitliğiyle süzülmemiş geliştirme tanısı. Hücreler sırasıyla kutusuz ortak tamsayı hedefi ve [Common](SPRIGJOINT.md) ile kutu ve FP16 sonrasında RGB8'de bir kodu aşan RGB adımlarını gösterir. Ağırlık sütunu aralık cezasının çarpanı.

| Terim | Ağırlık | Tur | Başarısız / 105 | P | Q | Ters |
|---:|---:|---:|---:|---:|---:|---:|
| 12 | 0 | 4 | 18 | 13 / 4 | 2937 / 2488 | 4831 / 3230 |
| 12 | 25 | 4 | 25 | 41 / 11 | 916 / 1648 | 1053 / 1964 |
| 12 | 250 | 4 | 42 | 11 / 6 | 310 / 1272 | 125 / 1416 |
| 12 | 2500 | 4 | 47 | 7 / 5 | 271 / 1209 | 83 / 1352 |
| 16 | 0 | 3 | 0 | 9 / 1 | 1936 / 2201 | 2797 / 2735 |
| 16 | 25 | 4 | 2 | 72 / 21 | 1012 / 1743 | 715 / 1911 |
| 16 | 250 | 4 | 36 | 19 / 12 | 313 / 1307 | 120 / 1446 |
| 16 | 2500 | 4 | 43 | 3 / 2 | 221 / 1188 | 69 / 1341 |

16 terim ve 2.500 ağırlığında ters yönde ham RGB sınırını aşan tek olay, ortak hedefte 69, saklanan çıkışta 1.341 olay var. Aynı tabanda Q'nun ham aşımı 11.282’den 16.630’a yükseldi. Q bir kod oynadığında ortak kayma için çok küçük bir pozitif değişim ham kanalı bir kodun az üstüne çıkarabilir. Karesel uzaklığın düşük olması olayın yokluğunu göstermez.

Ortak hedefte her yönde yeni renk farkı sayısı sıfırdı. Son RGB8'de R−G ve B−G için bir kodu aşan hareket sayısı sekiz çözümde de P için 0, Q için 441 ve ters için 529 oldu. Bu ölçüler sentetik hareketlere aittir. Hareketli oyundaki veya NVIDIA kaydındaki renk değişimini temsil etmez.

Eğitimde en az bir başarısız koşul bulunan çözümleri aday olarak seçmiyoruz. Geçen tek çözümde de Q ve ters hareketin son RGB8 kayıpları nedeniyle geçiş yok. Devamında aynı renk hedefinin sınırlı çıkışta erişilip erişilemediği inceleniyor.
