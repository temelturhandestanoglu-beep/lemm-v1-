# Faz payına duyarsız hesap • Ön eleme

[Giriş ve çıkış ölçümü](ATTRIBUTION.md) tek bir renk farkının iki aşamada aynı davranmadığını gösterdi. Sınanacak önerme, aynı giriş X ve aynı iki aşamalı toplam Q varsa birinci katkının payının 3,00 çıktısını etkileyememesi. Öteki gözlemler ve kullanıcı gücü sabit tutulacak. Renk ve ayrıntı hedefi üçüncü NVIDIA çıktısı. Görüntüleri yumuşatmak, renkleri griyle karıştırmak ve gücü azaltmak kabul edilmiyor.

Yalnız eğitim grubunun 96 bölgesi kullanılacak. Artışı sıfırken sabit kalan dört hesap denenir. Kaynak renk değişimi S = Q − X ile ortalaması M, karanlık ve aydınlık koşullardaki iki doğrusal tepkiyi verir. İkinci hesap göreli enerjiye, üçüncüsü artışın bileşen başına eğriliğine, dördüncüsü bu iki etkene birlikte bakar. Hiçbiri P’yi, geçmişi, komşu rengini, V3’ü veya faz numarasını girdi olarak almaz. Bu kapsamda genel aydınlatma değişiminde de aynı değişmezlik gerekir.

Önce aynı toplam için farklı faz ayrışımlarının tam özdeşliğini kontrol et. Ardından sabit 288 bölge, 192 çizgi koşulu ve 48 açılmayı V3 ve önceki yöntemlerle karşılaştır. Bunlar geliştirme denemesi. Sabit renk gözlemi veya simülasyondaki kazanç gerçek oyunda geçiş kanıtı değildir.

## Değişmezliği ayrı sınamak

[Derlenmiş merkez hesabı](splitprobe.py) her aday için aynı 65.536 gözlemde X ve ham Q sabitken önce P’yi, sonra P ile birlikte fazı ve güven açığını değiştirdi. Çıkış dört adayda da bit düzeyinde aynı kaldı. Rastgele örneklerin yarısında X’in üç kanalı da [0,48] kod aralığındaydı. Kalan yarıda tüm aralık kullanıldı. Bu çekirdek sınavı gruplu hesapla sınırlıdır.

[İkinci denemede](evidence/splitprobe.json) ham Q'nun üç kanalında birbirinden bağımsız, ±0,425 kod aralığında iki farklı kesir seçtik. 65.536 çiftin hepsinde FP16 üzerinden RGB8'e çevrilen Q değerlerinin aynı olduğunu kontrol ettik. Son denemede üç kanala aynı sayıyı ekledik. Yalnız RGB8'de R−G ve B−G değişmeyen 40.479 çift ölçüldü. Çıkışta bu farklardan herhangi birinin bir koddan fazla değiştiği çiftlerin sayıları aşağıda.

| Yöntem | Aynı RGB8 | Tepe | Ortak değişim | Tepe |
|---|---:|---:|---:|---:|
| Netgain | 5.863 | 3 | 777 | 2 |
| Potential | 5.684 | 3 | 833 | 2 |
| Bend | 6.079 | 3 | 493 | 2 |
| Combined | 5.892 | 3 | 566 | 2 |

Ham Q’ya göre değişmezlik, aynı görünen Q için yeterli olmadı. Merkezin girişini 8 bite indirmek hassasiyet ve ton geçişi kaybı yaratabileceği için böyle bir ürün değişikliği yapılmadı. Bu sayılar gerçek oyun içindeki sıklığı ölçmez. Deney, ara faz dağılımı değişmese bile küçük ham farkların geçişleri neden bölebileceğini gösteriyor.

## İlk eleme sonuçları

| Aday | N3 | N1 | N3 kaybı / 288 | 192 koşulda yeni renk / boş | 48 açılmada iz | Dalgalanma | Statik matematik komutu |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3 | 4,0588 | 7,6103 | 0 | 0 / 0 | 0,9006 | 2,4808 | 10.754 |
| Shield | 3,5220 | 8,7716 | 104 | 196 / 260 | 0,4204 | 1,0928 | 10.884 |
| Netgain | 3,4352 | 9,4035 | 89 | 34 / 68 | 0,9880 | 2,7408 | 10.750 |
| Potential | 3,4185 | 9,3615 | 77 | 52 / 44 | 0,9927 | 2,7498 | 10.762 |
| Bend | 3,4073 | 9,3724 | 97 | 28 / 68 | 0,9808 | 2,7452 | 10.767 |
| Combined | 3,3846 | 9,3981 | 84 | 22 / 52 | 0,9924 | 2,7789 | 10.781 |

Dört yöntemin de 48 açılmanın tamamında dalgalanması arttı. Aynı karede iki geçişten gelen toplamın güvenilir olduğu varsayımı bu koşullarda yetersiz. Netgain’de derlenmiş matematik işlemi sayısı dört azaldı. Dördünde de okuma, yazma ve bariyer sayıları V3 ile aynı. Bunlar GPU zamanlaması ölçmüyor.

## Simetrik sınırın etkisi

[Kayıt 2.330](evidence/limiter.json) aynı girişte kesirlerin etkisini gösteriyor. X = (1, 20, 10). İki toplam da FP16 ile saklanıp 8 bite çevrildiğinde (1, 34, 20) oluyor. Netgain’in 3,00 hesabı çıktıda (3, 37, 23) ve (1, 38, 23) veriyor. R−G farkı −34'ten −37'ye kayıyor. İkinci örnekte kırmızı toplamı 0,6314, artış önerisi 1,1189 kod. Simetrik sınır artışı 0,6314 ile sınırladığında çıkış 1,2628 kod oluyor. Siyah ucunda pozitif artışın bu sınıra değdiği aralıkta sonuç 2Q, türevi 2. Beyaz ucunda negatif artışın değdiği aralıkta sonuç 2Q − 1, yine türevi 2. Bu formüller normalleştirilmiş kanala ve bu iki etkin kısıta özgü.

[Sadece CPU karşı deneyinde](limiter.py) 14 kodluk ve çıkış aralığına bağlı diğer iki sınırı koruduk. Simetrik sınırın sonucu ne kadar değiştirdiğini saydık. İşlemci ve Vulkan'daki toplam olay sayıları dört aday için de eşleşti. Bu eşleşme tekil bütün ham değerlerin özdeşliğini kanıtlamaz.

| Yöntem | Sınır etkin çift | Simetrik sınır hariç olay | Ekledi | Önledi | Sınırla olay | Sınır etkisizken de görülen |
|---|---:|---:|---:|---:|---:|---:|
| Netgain | 694 | 5.819 | 52 | 8 | 5.863 | 5.738 |
| Potential | 952 | 5.614 | 86 | 16 | 5.684 | 5.506 |
| Bend | 927 | 5.996 | 89 | 6 | 6.079 | 5.894 |
| Combined | 1.136 | 5.801 | 103 | 12 | 5.892 | 5.680 |

Sınır uçtaki örneğin büyümesine katkıda bulundu. Her yöntemde olayların %96'dan fazlasında bu sınır hiç devreye girmedi. Görüntüde doygunluk kaybı ya da taşma riskine girmeden kök sorunu incelemek için sınırı değiştirmedik.

## Aynı çapraz dönüşü tekrar oynatma

[Önceki eğik nesne kaydının](DIAGONAL.md) V3, Shield, Track ve Settle sonuçları tüm ölçüleriyle ve yürütülen shader özetleriyle eşleşti. İkinci oynatmada yeni yöntemler dışındaki dört kontrol korundu. Bu 1.536 kare tekrar niteliğindedir. Her yeni yöntemde ilk açık kare, üç karelik dalgalanma ve sabit V3 maskesinde yeni adımlar sekiz koşulun sekizinde geriledi. Durma hatası ortalamada iyileşse de Combined ve Potential için birer, Netgain ve Bend için ikişer koşulda yükseldi. [Ölçümler](evidence/diagonal_invariant.json) ve [üretim](repeatdiag.py).

## Dokuzuncu seri • Yazılımsal Vulkan

İki vekilde [ana](evidence/invariant-base.txt) ve [alternatif](evidence/invariant-alt.txt) kayıtlar V3 eşitlik denetiminden geçti. Düz duvarda ortalama izi V3’ün altına indirebilen tek Toplam adayı Combined oldu. Dört koşulda daha iyi, dört koşulda daha kötüydü. En büyük iz kaybı ana vekilde 45 kare/sn koşulunda +0,03274 kod. Ortalama dalgalanma %3,07 arttı.

| Aday | Düz iz | Düz dalgalanma | Düz dalgalanma kaybı / 8 | Koyu doku izi | Koyu doku dalgalanması | Işık |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,09646 | 0,07458 | 0 | 0,82018 | 0,64926 | 0,71453 |
| Netgain | 0,11891 | 0,12430 | 8 | 0,72237 | 0,70104 | 0,78738 |
| Potential | 0,10860 | 0,10361 | 6 | 0,72720 | 0,69833 | 0,78324 |
| Bend | 0,17544 | 0,12649 | 8 | 0,69302 | 0,69489 | 0,78526 |
| Combined | 0,09273 | 0,07686 | 4 | 0,67645 | 0,69023 | 0,79318 |

Combined için koyu dokuda ortalama iz %17,52 azaldı. Aynı dokuda dalgalanma %6,31, ani ışık hatası %11,01 arttı. 2.304 çizgi koşulunda renk karşılaştırmasında 314, boş zemin karşılaştırmasında 392 yeni adım kaydedildi. [Bütün kayıplar](evidence/all_regressions.json) aynı adayın hanesine işlendi. Geçiş yok.
