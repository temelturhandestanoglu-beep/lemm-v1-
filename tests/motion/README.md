# XeFG 3×/4× hareket düzeltmesi

**Kodda doğrulandı.** H1, yalnız ayrı 32 bit oyun kurulumu ve oturumluk menü seçimiyle kullanılabilir. HAREKET-KUR mevcut standart köprüyle normal H1 çekirdeğini, doğrulanmış E4 köprüsüyle E4 uyumlu H1 çekirdeğini eşleştirir. Dağıtım ZIP’inde KUR ve DENEYSEL-KUR değişmeden kalır. İkinci çekirdek için `tools/motion-release/compose.py` sabit E4 kaynaklarını CI çalışma dizisinde birleştirir. E4 dalına yazmaz. FG ve F5 koruma listesi değişmez.

## İşleme

Köprüden gelen SDR renk ve F5 vektörleri okunur. Hareket tahminini doğrulamak için 12 piksel uzaklıktaki yatay ve düşey yönde simetrik örnekler kullanılır. Bu ortalama kamera hareketinin doğrusal değişimini dengeler. 6 piksel yarıçapta üç benzer komşu ve merkezden daha çok ayrışan hiçbir komşu olmaması şarttır. Bu koşul, ön plandaki bir yüzeyin yanında karışan hareketin ara sıra düzeltilmesini sınırlar.

Doku değişimi düşükse işlem yapılmaz. Aday hareket, önceki karede dokuz konumda özgün hareketle karşılaştırılır. Ayrıca, gerçekten uygulanan yarım hassasiyetli adımın merkezdeki parlaklık uyuşmazlığını 1,5 kod değerinden, dokuz örneğin ortalamasını 0,5 kod değerinden fazla azaltması şarttır. Eşleşme yetersizse özgün vektör korunur. Bu denetim XeFG’nin ürettiği görüntüyü ölçmez. İlk kare, geçiş ve kesimde düzeltme yapılmaz. Bitişik dört komşudan en az ikisi merkezle aynı hareketi destekliyorsa blok hatası riski nedeniyle adım 0,125 piksele indirilir. Diğer durumlarda yuvarlama öncesi üst sınır 0,375 pikseldir. 2× çarpanında GPU geçişi çalışmaz. Mochizuki ve Frame Reuse her zaman orijinal F5 verisini alır. Ayrı doku yalnız XeFG hareket girdisi olarak, gerçek ve istenen çarpan uyuyorsa kullanılır.

GPU maliyetini iki zaman damgasıyla izler. Yeni bir bekleme veya arka tampon okuma yoktur. Önceki komut listesinin mevcut tamamlanma denetiminden sonra 16 baytlık süre verisi okunur. Süre koruması ilk sekiz işlemde, her 32 işlemde ve pahalı bir işlemin ardından örnek alır. Donanımda ilk maliyetin veya iki örnek arasında yükselen yükün önce fark edilmesini garanti etmez. Otomatik geri dönüş, ölçüm hatasında veya süre sınırı aşıldığında oturuma ait seçimi kapatır. 2560×1440’ta iki R8 ve bir RG16F dokusunun ham boyutu toplam 21,1 MiB’dir. Kullanılan gerçek bellek sürücüye bağlıdır.

## Denetimler

**Benzetimde/WARP'ta ölçüldü.** `measure.py` ve `warp.cpp` Windows WARP üzerinde korunan F5 kodunu ve H1 shader’ını çalıştırır. `transitions.py` aynı yüzey noktasındaki vektör hatasının ardışık iki karedeki değişimini ölçer. Aynı çift için özgün, iki karede de açık, yalnız ilk karede açık ve yalnız son karede açık sonuçlar hesaplanır. Özgün fark 1 pikseli aşmamışken yeni fark aşarsa kontrol başarısız olur. Önceki karede görünmeyen pikseller ayrıca raporlanır. Kabul için yeni aşım olmaması, konum hatasının kötüleşmemesi ve gerçek bir değişim gerekir. Tüm konumlarda mutlak hata sıfır olamaz.

`wide.py` dönen kameralı 720p ve 1440p sahnelere bir hareketli panel ve ince şeritler ekler. 720p örneğinde ilk yöntemle ön plandaki bir konumda vektör hatası küçüldüğü halde zamansal fark 0,989’dan 1,354 piksele çıktı. Merkezin en belirgin aykırı değer olmasını isteyen kontrol bu yüzden eklendi. `clock.cpp` gerçek D3D12 zaman sorgularını ayrı test eder. WARP yazılımsal olduğundan kalite ölçümünde maliyet koruması etkin değildir. `budget.cpp` ve `window.cpp` değişen koşullarda çalışma iznini ve süre sınırlarını denetler.

**Oyunda doğrulanmadı.** Bu düzenek XeFG ara karelerini, NR ile ekrana çıkan sonucu, fiziksel ekranın kare aralıklarını veya giriş gecikmesini ölçmez. H1 küçük ve seçici bir düzeltmedir. Gerçek oyunda algılanabilir katkısı bilinmiyor.
