# 17. seri · Kısmi güven ve küçük katkılarda sayısal doğrulama

**Yedi bankadaki 30.058.368 kanal karşılaştırmasında ham sınır aşımı veya RGB8 ayrımı görülmedi.** Dört adayın her birinde en büyük ham fark 0,0000151992 koddu. FP16’ya çevrilen tek bir kanalda ayrım oluştu. Kabul eşiği 0,0001 kod olarak korundu.

| Aday | İlk altı bankada tepe | Ek bankada tepe | Ham aşım | FP16 ayrımı | RGB8 ayrımı |
|---|---:|---:|---:|---:|---:|
| Cairn | 0,0000151992 | 0,0000151992 | 0 | 1 | 0 |
| Talus | 0,0000151992 | 0,0000151992 | 0 | 0 | 0 |
| Mica | 0,0000151992 | 0,0000151992 | 0 | 0 | 0 |
| Shale | 0,0000151992 | 0,0000151992 | 0 | 0 | 0 |

Geçmişin kapatıldığı `disabled` bankasında dört adayın iki fazı da FP32 düzeyinde birebir eşleşti. Yeni `micro_gap` bankasında yöntem ve faz başına 24.883 ile 24.948 kanal tam FP16 orta noktasına geldi. Bu bankada FP16 sonucu farklı olan kanal yoktu.

**Cairn’deki tek FP16 ayrımı** `independent_raw` bankası ayrı çalıştırıldığında tekrarlandı. Faz 0, sıfırdan başlayan 90.815 numaralı satır, kırmızı kanal, boşluk ağırlığı 0,5. NumPy 0,9240723252296448, Vulkan 0,924072265625 verdi. İkinci sayı iki FP16 değerin tam ortasında. FP16’ya geçişte sonuçlar 0,92431640625 ve 0,923828125 oldu. Her ikisi de RGB8’de 236 koduna yuvarlandı.

## Ölçüm

[Parite betiği](supportparity.py), üretilen temiz shader içinden grup içi `v4_picture` fonksiyonunu alır. Her yöntem ayrı derlenir. SPIR-V doğrulandıktan sonra Vulkan’ın işlemci aygıtında çalıştırılır. İki faz ve güç 3,00 için aynı girdiler NumPy FP32 ile hesaplanır. V3, denenen yöntemlere girdi olmaz. Bu sınama tam görüntüyü, grup dışı yolu, oyun performansını veya fiziksel ekran kartını kapsamaz.

Dondurulan kaynaklar `028577ca956afb07a83007f137945a717c6ea933` sürümüyle karşılaştırıldı. Dört temiz shader da [maliyet kaydındaki](evidence/cost-support.json) SHA-256 özetleriyle eşleşti. Ölçümde NumPy 2.3.5, glslang 15.2.0 ve llvmpipe LLVM 19.1.7 kullanıldı. Dört kontrol testi geçti.

Önceki [altı bankanın](SPECTRUMPARITY.md) SHA-256 özetleri [16. seri ölçümü](evidence/parity_spectrum.json) ile eşleşmelidir. Aday başına bu bankalar 6.728.160 kanal içerir. Temel karşılaştırmada görünen `slots` bankası bunun içindeki 1.337.976 kanaldır. Yeni banka 786.432 kanal daha ekler. Yedi bankada toplam 7.514.592 kanal karşılaştırılır.

## Önceden sabitlenen ek banka

`micro_gap` bankasının tohumu 1796831, SHA-256 özeti `bf3db37d6d348f4e59d4a322d219d36cd6fdea21eedc14cb9bed415fe7131d78`. Her grupta 1.024 merkez vardır.

- **Küçük değişimler.** X, P ve Q kanalları çok koyu veya çok açık bir taban çevresinde 1/16.384 ile 1/8 kod arasında oynatılır. Geçerli RGB aralığına kırpılır.
- **Sınırlayıcı.** Q için 0,6 ve 14,6 kod ile karşı uçtaki 254,4 ve 240,4 kod sınanır. FP32’de hemen alttaki ve üstteki değerler de kullanılır.
- **Dönüş.** P kanal başına 0,5 ile 18 kod uzaklaşır. Q ters yönde ilerleyip X’in en çok 1/8 kod yakınına gelir.
- **Yuvarlama.** Q kanalları, FP16’da komşu olup farklı RGB8 kodlarına yuvarlanan sayıların tam ortasına yerleştirilir. 255 sınırın tamamı kapsanır. Her dördüncü satırda X, P ve Q özdeştir. Diğerlerinde X ve P küçük miktarda değişir.

Her merkezde iki faz ve geçmişin açık veya kapalı olması ayrı sınanır. Boşluk ağırlığı sıfır ile bir arasındaki 16 değeri alır. Bunlar 2⁻²⁴, 2⁻¹⁴, 0,001, 0,125, 0,25 ile 0,5 ve 0,75’in kendileri ve FP32’de iki komşusu, 0,999, 1−2⁻¹⁴ ve 1−2⁻²⁴ değerleridir. Merkez değişimi 0,5 ve 3 kod, geçmiş katkısı farkı ise 0,5 ve 2 kod yakınlarını da içerir. Bu değerler gerçek görüntü hattındaki görülme sıklığından bağımsız olarak aritmetiği zorlamak için seçildi.

## Sayımlar ve tekrar

Ölçüt, yuvarlama öncesinde mutlak kanal farkının 255 katıdır. Tek bir değer 0,0001 kodu aşarsa betik sonucu kaydettikten sonra başarısız çıkar. FP16 ayrımı, tam orta noktada görülen ayrım ve sonraki RGB8 ayrımı ayrıca sayılır. [Kayıtta](evidence/parity_support.json) `all` ilk beş, `expanded` ilk altı, `micro_gap` yalnız yedinci, `combined` yedi bankanın toplamıdır. Her fazın satır ve kanal indisleri sıfırdan başlar. `failed_channels` ham sınırı aşan konumları verir. `rounded_channels` ayrışan konumlarla birlikte iki RGB8 kodunu verir. Boşluk ağırlığı, geçmiş durumu ve merkez grubu aynı örneklerin üç ayrı dökümüdür.

[Kontrol betiği](test_supportparity.py) örneklerin bağımsız özetlerini, sayımları, alt grupları ve kayıpların toplamda yer almasını doğrular. Yapay tek kanal hatasıyla bir konum ya da sayacın kayıttan silinmesini de sınar. Depo kökünden yerel deney ortamındaki tekrar komutları

```bash
source /workspace/scratch/env.sh
cd arastirma/sade-v4/odak
taskset -c 4 python3 -B test_supportparity.py TestBanks
taskset -c 4 python3 -B supportparity.py --phase support
taskset -c 4 python3 -B test_supportparity.py
```

Ölçüm dosyasının SHA-256 özeti `4530054d328a93fb19036f5c4a819fdde053ec4939f90e93624d09e332e56e30`.
