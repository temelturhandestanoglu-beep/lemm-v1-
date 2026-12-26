# Odak • Sabit görüntüde 3,00

[İlk üç adayın sonuçlarında](evidence/stills.json) Secant, V3’e göre dokuz grubun her birinde N3 hatasını düşürdü. Toplam azalma %7,23. Ancak aynı karşılaştırmada 288 bölgenin 178’inde yerel hata büyüdü. Koyu alan, koyu renk ve koyu kenar hataları dokuz grubun tamamında arttı. Odak Solo ve Union için N3 hatası genel olarak da yükseldi.

## Karşılaştırma

Birim 8 bit RGB kodu. N3 ve N1, NVIDIA tarafında sırasıyla üçüncü ve ilk değerlendirme çıktısına göre hatanın kareli ortalamasının kareköküdür. 3,00 burada Sade’nin güç ayarıdır. Görünen JPEG değerleriyle yapılan bu hesap, hareketli sahneyi veya donanım maliyetini ölçmez. Odak Solo, [bu dizindeki modelin](model.py) kanal başına güven kullanan seçeneğidir. Eksen’de aynı adla geçen deney farklı bir formül kullanır.

| Yöntem | N3 | N1 | Koyu | Koyu renk | Koyu kenar | Yatay fark | V3’ten kötü bölge / 288 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,0588 | 7,6103 | 2,6305 | 1,9896 | 3,9592 | 2,4991 | 0 |
| İkinci geçiş | 5,1267 | 5,9746 | 3,0555 | 1,9933 | 4,4003 | 2,3901 | 270 |
| Shield | 3,5220 | 8,7716 | 2,5964 | 2,0531 | 3,8114 | 2,4478 | 104 |
| Odak Solo | 4,1301 | 8,9022 | 3,2692 | 2,6699 | 5,2756 | 3,0042 | 226 |
| Union | 4,1646 | 8,9227 | 3,3127 | 2,6585 | 5,3338 | 3,0345 | 227 |
| Secant | 3,7653 | 8,6457 | 2,8408 | 2,1177 | 4,2777 | 2,5480 | 178 |

Üç adayda da en büyük yerel N3 gerilemesi Standard stilinde 51 numaralı bölgede oldu. Hata V3’te 3,1240, Odak Solo’da 6,2770, Union’da 6,4039, Secant’ta 4,4954. Secant’ın en büyük iyileşmesi aynı stilin 28 numaralı bölgesinde görüldü. Hata 9,5739’dan 5,0846’ya indi.

Yatay hata Secant’ta 7/9, diğer iki adayda 9/9 grupta arttı. Üç adayda N1 hatası dokuz grubun tamamında arttı. Katsayı grupları ayrı tutuldu. Bu üç grupta da tüm adaylar koyu alan, koyu renk, koyu kenar ve N1 ölçülerinde geriledi. Her iki bölümde de V3’e göre yeni uç değere giden kanal sayısı hem yuvarlamadan önce hem de 8 bit yuvarlamadan sonra sıfırdı. Görüntüde zaten uçta olan kanallar bu sayıma girmez.

## Ayrıntı ve renk

Ek tanılarda gradyan, parlaklığın yatay ve düşey komşu farklarının RMS değeridir. Parlaklık için R, G ve B katsayıları 0,2126, 0,7152 ve 0,0722. Gradyan hatası aynı işlemi N3’e göre farka uygular. Renk genliği, R−G ve B−G bileşenlerinin RMS değeridir. Genliklerin yakınlığı tek başına doğru ton veya ayrıntı kanıtı vermez.

| Yöntem | Gradyan | Gradyan hatası | Renk genliği | Koyu renk genliği |
| --- | ---: | ---: | ---: | ---: |
| N3 | 5,7800 | 0,0000 | 16,3456 | 8,5353 |
| V3 | 5,1818 | 2,7047 | 16,9185 | 8,3570 |
| Shield | 5,3991 | 2,6795 | 16,4146 | 8,0670 |
| Odak Solo | 5,3691 | 2,9101 | 16,2211 | 8,4569 |
| Union | 5,3811 | 2,9411 | 16,2129 | 8,4499 |
| Secant | 5,2825 | 2,6837 | 16,2853 | 8,2784 |

## Veri ayrımı ve tekrar

[Dokuz kaynak JPEG](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) tek bir The Witcher 3 sahnesinin Standard, Natural ve Cinematic stillerini içerir. Her stil için 1, 2 ve 3 geçişli karşılaştırmalar kullanılır. [Okuyucu](../koruma/settled.py) dokuz dosyanın [SHA-256 özetlerini](../koruma/pins.json), RGB biçimini, 5760 × 1170 boyutunu ve aynı stilin üç giriş panelinin eşitliğini doğrular. Üst 192 satır çıkarılır. Odak adaylarına yalnız giriş, ilk AMD çıktısı ve ikinci AMD çıktısı verilir. V3 ve Shield ayrı hesaplanır.

[Eksen ölçüleri](../eksen/tiles.py) ve [grup ayrımı](../eksen/decision.py) korunur. İlk 960 satır 8 × 16 bölgeye ayrılır. 120 × 120 bölgenin her kenarından altı piksel çıkarılır. Sıfırdan başlayan satır ve sütun için kimlik `16 × satır + sütun`, grup ise `(sütun + 2 × satır) % 4`. Grup 0 her stilin katsayı bölümüdür. Grup 1–3 toplam 288 bölge ve 3.359.232 piksel içerir. Stiller aynı konumları tekrarlar ve bu sahne geçmiş deneylerde görülmüştür. Grup RMS değerleri eşit ağırlıkla kareli ortalama üzerinden birleştirilir.

- Girişte `(R+2G+B)/4 ≤ 0,105` ise piksel koyu sayılır. Koyu kenarda ayrıca girişin dört komşu ortalamasından en az bir kanalda 5/255 veya daha fazla ayrılması gerekir. Yatay fark, aynı bölgede yan yana iki koyu pikselin RGB hataları arasındaki farktır.
- `test` ve `fit` özetlerinde `higher`, ölçünün V3 değerini 1e−10’dan fazla aştığı grup sayısıdır. `groups` altında her stil ve grup için `ids` ile aynı sırada `tile_N3` değerleri tutulur. Bölgenin ortalama karesel hatası V3’ü 1e−9’dan fazla aşarsa kimliği `worse_ids` içine girer. `changed8`, V3’e göre en az bir kanalı değişen piksel sayısıdır.
- Her çalıştırmada V3, ikinci geçiş ve Shield’ın 12 gruptaki ortak ölçüleri [önceki kayıtla](../eksen/evidence/tiles.json) karşılaştırılır. Mutlak fark 1e−9 veya daha büyükse hesap durur. Ek tanılar [önceden belirlenmiş ölçütleri](../ON-KAYIT.md) değiştirmez.
- İlk tekrarda 468 kontrol değerinin tümü birebir eşleşti. Standard stilinin 3. grubunda N3 kendisiyle karşılaştırıldığında hata sıfırdı. V3 çıktısı her bölgenin içinde yatayda bir piksel döngüsel kaydırıldığında N3 hatası 5,1126’dan 9,1783’e yükseldi ve 32 bölgenin tamamı kötüleşti.

Dokuz JPEG’i dosya adlarını koruyarak tek dizine koyun. Deneyde Python 3.12.14, NumPy 2.3.5 ve Pillow 13.0.0 kullanıldı. Aşağıdaki komutlar `odak` dizininde çalışır. `--candidate` seçeneği aynı üç girdiyi alan başka bir `pic` işlevinin kaynak dosyasını seçer.

```sh
python3 -B stills.py /workspace/scratch/data --candidate model.py --out /tmp/stills.json
cmp evidence/stills.json /tmp/stills.json
```
