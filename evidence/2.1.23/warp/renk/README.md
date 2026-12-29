# Apply rengini ve WARP çıkışlarını denetleme

**Ret.** Kanal başına düzeltme, bazı adaylarda luma oranının bıraktığı renk sapmasını giderdi. Geniş eğri bantlar ve istenen ışık kaybı kaldı. Ürünün kendi EdgeLine işleviyle 260 karşılaştırmanın tamamında Apply sonucu FP16 düzeyinde aynı kaldı. Bu nedenle tek başına Apply değişikliği ürün sorununu çözmüyor.

## Windows kayıtlarının doğrulanması

[Ön kayıt](RENK-ONKAYIT.md) yeni deneyden önce yazıldı. Üç arşiv a3450277 sürümünden. İlk ölçümdeki 97×65 girişleri, maskeleri, kaynakları, geçici başlıkları, deney düzeneğini ve hücrelerin iki başlangıcını [betikle](../../../../tests/lab222/warp_rgb223.py) denetledik. Normal ve açılmış döngüler ayrı. A/B/C renk ve komşuluk, D yapay yüzey bilgisi kullanır. Her hücre 24 pozitif ve beş kontrol içerir.

| WARP arşivi | Ortam | Tam hücre | FP16 çıkış özeti eş |
|---|---|---:|---:|
| 18184871085 | Server 2025, sistem, Agility | 36/36 | 1.044/1.044 |
| 18183258454 | Server 2025, imzalı, Agility | 36/36 | 1.044/1.044 |
| 18182879951 | Server 2022, sistem | 24/36 | 696/696 |

2022’de A/B/C Surface 8 ve 10 bit, normal ve açılmış döngüyle ilk karede iki kez aygıt kaybetti. 12 hücrede toplam 24 deneme, sıfır geri okuma, `0x887a0005`, fence `UINT64_MAX`. Aynı DXBC programları 2025’te tamamlandı. 2022’de ürün, D ve tüm Apply hücreleri tamamlandı. Aradaki Windows, sürücü ve Agility farkları tek başına bir kök neden göstermiyor. Eksik hücrelere puan atanmadı.

Eşleme için ürünün 2.1.22 ZIP içindeki doğrulanmış DXBC programları ve adayların kayıtla aynı HLSL kaynakları Linux llvmpipe Vulkan üzerinde çalıştı. UNORM girişleri FP32 okundu. RGBA32F sonucu iki bağımsız yürütümde bit eşitliği gerektirdi. Pozitif sonucu sıfıra doğru FP16’ya kesince **tamamlanmış tüm Windows çıktılarının SHA-256 değerleri eşleşti**. Bu eşleşme dönüşüm varsayımını bu veri için destekler. Eski sürücünün başarısız komutlarını yeniden üretmez. Windows tabloları arasında ortak hücrelerde tüm sahne değerleri aynı. Yerel değerlendirmede tamsayılar ve kararlar birebir, kayan noktalı ara toplamlarla Windows arasındaki en büyük fark 2,85 × 10⁻¹⁴ altında. Eşiklere tolerans eklenmedi.

**Ham karar korundu.** İlk tabloda C ve U en yakın FP16’ya yuvarlanmıştı. Pozitif SDR8’de 2.915, kontrol SDR8’de 2.658 alfa farkı, aynı UNORM kodu ve ürünle aynı çıktı alfasına rağmen görüldü. SDR10 alfa farkı sıfır. Yuvarlama RGB’yi de etkilediği için ham taşma sayılarının tümü yeni bir kusura yüklenemez. [İki ayrı kararda](gates.csv) özgün ve sıkı ölçütle 1.044 satırdan geçen yok. Ürün referansı bu sayıya dahil. Yeni kapılar D’nin `curve-1-0` örneğinde sekiz satırda ikişer artan parlak piksel, A/B/C’nin SDR8 emisyon kontrolünde 12 satırda 151’er temizden hatalıya dönüş gösteriyor. Ham temizlik RGBA eşitliği arıyor. Aynı işlemden geçmiş ürünle eşlenince emisyon kontrolündeki RGB farkı 260 piksel. Bu fark iki bit derinliğinde de gerçek.

## Sadece Apply bileşiminde renk deneyi

[GoruntuKoruma.h](../../../../OptiScaler/dlssnr/amd/GoruntuKoruma.h#L463) içindeki Apply çıkışı, EdgeLine’ın RGB değerlerinden yalnız luma oranını alıyor. Bu, renkli halkada luma neredeyse doğruyken tonu bozabiliyor. Laboratuvar kopyasında yalnız pozitif kanal fazlasını aynı çıkıştan çıkardık. İkinci bir filtre çalıştırmadık. HUD, tonu eşleme, dither ve geçmiş kapalı. Yeni deney **Vulkan** üzerinde çalıştı. Windows arşivleri eski yolları doğruluyor.

B adayının 22301, `straight-4-0`, SDR8 örneğinde x=43, y=32 pikseli için aynı yoldan geçirilmiş temiz ürünün SDR kodları yaklaşık (48,00 / 41,99 / 52,98). Önceki Apply (41,28 / 45,42 / 38,69) verdi. En büyük kanal farkı 14,29 kod. 260 piksellik şeritte luma mutlak hata toplamı yalnız 0,01236 iken RGB mutlak hata toplamı 24,91455. Kanal deneyinde ikisi de sıfır. Aynı örneğin birincil ham puanı yine ret.

![Yapay örneklerde renk sapması, geniş bant ve istenen ışık kaybı](kanal.png)

[32. satırdaki üç kanalın ölçülen değerleri](kanal.csv). İlk sırada renk düzeldi. İkinci sırada 16 piksellik eğri bant kaldı. Son sıradaki istenen emisyon iki yöntemde de sönüyor.

## Bağımsız 1162047

Ölçümde her biçim için beş program, her programda 80 pozitif ve 21 kontrol etiketi var. 80 pozitif ayrı girdidir. 21 etiket 15 farklı F/U çiftidir. `rim/metal/wet`, `sun/bloom`, `fire/neon`, `fog/smoke` ve `subtitle/menu` kendi aralarında eş. Tekrarları bağımsız sahne saymadık. Geliştirmeyle aynı F/U çifti yok.

| Yöntem | SDR | En düşük G(B,K) | Yalnız iki oranı geçen | Eşlenmiş RGB toplamı önce → sonra | Eşlenmiş yeni veya artan koyu piksel önce → sonra | Artan parlak piksel sonra |
|---|---|---:|---:|---:|---:|---:|
| A | 8 | %16,67 | 42/80 | 12.295,56 → 10.730,45 | 6.939 → 0 | 8 |
| A | 10 | %16,67 | 60/80 | 12.218,88 → 10.696,00 | 18.475 → 0 | 8 |
| B | 8 | %72,14 | 59/80 | 3.527,45 → 799,21 | 12.443 → 0 | 45 |
| B | 10 | %71,59 | 77/80 | 3.448,31 → 801,71 | 29.152 → 0 | 45 |
| C | 8 | %51,84 | 58/80 | 4.650,58 → 1.986,47 | 12.144 → 0 | 393 |
| C | 10 | %51,84 | 76/80 | 4.564,53 → 1.980,94 | 28.576 → 0 | 391 |
| D | 8 | %41,35 | 55/80 | 5.083,90 → 2.480,27 | 11.027 → 0 | 550 |
| D | 10 | %41,36 | 73/80 | 4.992,89 → 2.463,59 | 27.000 → 0 | 551 |

İki oran H ve E’nin ayrı ayrı eski ürün çıktısının onda birini aşmamasıdır. Yalnız ilk iki sayısal sütun ham C hedefini kullanır. Eşlenmiş tanıda aynı temiz giriş eski ürün Apply yolundan geçirildi. Renk toplamları normalize SDR kanal hatalarının toplamıdır. Bu tanı birincil ret kararını değiştirmez.

* En düşük G(B,K) A’da `straight-12-0`, diğer üçünde `curve-16-0`. B adayının bu SDR10 karesinde ham B için H/D/E 463,5265 / 0,0045 / 463,5310 ve K için 131,7027 / 0,0222 / 131,7250. G(U,K) %71,66. A’da her iki biçimin `straight-16-1`, `curve-16-1` ve `corner-16-1` örneklerinde RGB hatası da arttı.
* A/B/C, istenen emisyon şeridinde 260 pikseli değiştirdi. C, SDR10 kenar ışığında 195 pikseli değiştirdi. D’nin temiz kontrolleri aynı yoldan geçen ürünle eşti ama geniş şerit ve artan parlaklık kusurları kaldı.
* [Tüm satırlar](rgb.csv) içinde iki tohum, iki bit derinliği ve beş programda ham kabul hem eski hem sıkı kuralla **0/1.040 pozitif**. 260 kontrol satırından yalnız `two` adlı SDR10 temiz kontrolü beş programda geçti. Yüzde verilmedi. Kalan ham retler doğrudan 255 farklı görsel bozulma anlamına gelmez.

## Tekrar

```sh
python3 -B tests/lab222/warp_rgb223.py evidence/2.1.23/warp /tmp/renk223 evidence/2.1.23/warp/renk/RENK-ONKAYIT.md
```

[Çalışma ortamına](../../TEKRAR.md) ek olarak Matplotlib gerekir. Arşiv dizininde yukarıdaki üç numarayla özgün `.zip` veya içindeki sıkıştırılmamış JSON baytlarını koruyan `.json.gz` gerekir. [Çalışma kaydı](rgb.json) kaynak, araç, program, giriş, FP32 ve FP16 çıkış özetlerini içerir. Betiğin sıfırla çıkması yürütme bütünlüğünü bildirir. Görüntü kabulü ayrı.

`oldAccepted/oldStrict` önceki Apply’ın, `trialOriginal/accepted` kanal deneyinin özgün ve sıkı kararıdır. `BH/BD/BE` ürün, `KH/KD/KE` deney, `GB/GU` birincil ve toplam yüzde. Küçük harfle başlayan `old_`, `rgb_`, `surface_` ve `ref_` eşlenmiş temiz ürünle karşılaştırılan önceki Apply, kanal deneyi, aday Surface ve ürün Apply sonuçlarıdır. `old_vs_rgb` iki bileşimin farklı piksel sayısıdır. Sade/Silver çıkarımı, gerçek derinlik, hareket, HDR, oyun, fiziksel GPU ve performans hakkında bu gözlemden kabul çıkarılamaz.
