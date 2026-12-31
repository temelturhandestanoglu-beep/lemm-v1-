**R42 deneme paketi, R52 son canlı deney · Neverball 1.6.0 · Linux x86-64, özel Xvfb, Mesa llvmpipe · 320×180 · R42 kesintisiz 10,149 saniye · Windows’ta kaynak denemesi bugün yapılabilir. RX 9070 XT doğrulanmadı.**

[Kaynak ZIP’i](delivery/r42-win-source.zip) boş, kısa bir dizine çıkarın. Windows PowerShell 5.1 x64 içinde ilk işlem `.\LNR.ps1 Kur`. Ardından `.\LNR.ps1 Oyna -Level easy -Height 1440 -Offline`. Başlangıçta kapalıdır. F3 açar ve kapatır. Çıkınca `.\LNR.ps1 GeriAl -Offline` ile özel kurulumu kaldırın. [Paket özetleri ve tüm seçenekler](README.md). ZIP’in ilk doğrulanmış uzak kopyası [b74f7daf](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b74f7daf19348be23f6e82349236b8611113ce39) içindedir.

## Aynı piksel ve aynı hedefte hata

Doğrusal RGB ortalama mutlak hata, küçük değer daha iyi. Her satırın kendi X’i ve bağımsız hedefi vardır. Üstteki iki küme daha önce açıldı. Oyun kayıtları geliştirme tanısıdır. Aynı satırdaki modeller karşılaştırılabilir.

| Hedef | X | S32 | G32 | R42 |
|---|---:|---:|---:|---:|
| ray2 FP32 |0,050172|0,033929|0,049544|0,031583|
| ray2 sRGB8 |0,050184|0,033968|0,049554|0,031711|
| Light32 FP32 |0,021682|0,064728|0,021395|0,023256|
| Light32 sRGB8 |0,021763|0,064738|0,021497|0,023351|
| İkinci lambayı geri getirme, aynı boy N, 9 an |0,016855|0,035858|0,017013|0,016025|
| İkinci lambayı geri getirme, dört örnek T, 9 an |0,020235|0,037559|0,019860|0,019320|
| Aynı sahnede tek lamba, dört örnek L, 9 an |0,004656|0,029594|0,007864|0,006476|
| Ayrı iki bölümlük Taa, 6 an |0,006217|0,031896|0,008434|0,006797|
| Gerçek Silver R/R2 |—|—|—|—|

[İki lamba ölçümü](light42game/KULLANIM.md) için X çiziminde GL_LIGHT1 kapatıldı. İki lamba açıkken üretilen T hedefine göre R42, X’ten %4,52 daha düşük hata verdi. S32, ışığı değişen kararlı iç bölgede 0,024091 ile R42’nin 0,026050 hatasından daha iyi. R42’nin tüm karedeki iyileşmesi bu bölgede S32'yi geçtiği anlamına gelmez. X ile aynı ışıkta üretilen L için R42’nin hatası X’ten %39,10 yüksek. [Ayrı Taa kayıtlarında](taa/evidence/r42.json) G2-F hatası 0,006068. Altı eşlenik örnekte de R42’nin ölçeri yalnız film kolunu seçti. Farklı çekimlerin ortalamaları birbirinden çıkarılmadı.

## S32 kazanımı ne kadar korundu?

Aynı sekiz ray2 ailesinin FP32 sonuçları. K, ham girdiye göre hata azalmasının S32’deki azalmaya oranı. Kırpılmadı. [Tüm aileler, eşli %95 aralıklar, yön, enerji, diğer α denetimleri](benefit/r42.json.gz).

| Grup | S32 | R42 | K |
|---|---:|---:|---:|
| Genel |0,033929|0,031583|1,144|
| Sabit |0,044565|0,044816|0,989|
| Hareketli |0,027486|0,023855|1,279|
| Ten benzeri |0,019472|0,017367|1,165|
| Saç |0,028777|0,025727|1,244|
| Kumaş |0,012385|0,009883|2,379|
| Metal |0,111229|0,109565|1,027|
| Taş |0,024312|0,031916|0,616|
| Bitki |0,017860|0,008598|2,136|

Y−S32 genel farkı −0,002346, 4.000 eşli örneğin %95 aralığı [−0,004030, −0,000496]. En kötü **vault-0** ailesinde gerileme +0,002309 FP32 ve +0,002314 sRGB8. Sınır +0,001. Geliştirme izdüşümü S32’de 0,381914, R42’de 0,795121. α=1 üst sınırda bile eşleşmedi. Eşit güç üstünlüğü iddiası yok. Light32 genelinde S32 güvenilir kazanım sunmadığından K tanımsız. R42 burada hem X’ten hem G32’den geride. Bu oranlardan Silver benzerliği hesaplanamaz.

Yeni fiziksel geliştirme dizilerinde X’e göre MAE azalması FP32’de 0,001486, sRGB8’de 0,001454. FP32’de tek piksellik kontrol R42’den 0,000247 daha iyi. [Eşli karşılaştırmalar](controls/r42-pairs.json.gz). Merkezde aynı 5×5 varken gerçek ışık ipucuna izdüşüm −0,00791, %95 aralığı [−0,02300, 0,00250]. T sabitken yanlış tepki %12,98. Gri kimlik hatası sıfır, gri gölge alanı hatası 0,019781 ve kanal ayrışması sıfır. [Görüş alanı ve nötr çiftler](field/r42-dev.json.gz). Yeni destek hesabı çevredeki gerçek ışık kaynağının yönünü güvenilir biçimde çıkarmadı.

## Hale ve hayalet izinin sınırı

R39’da koyu yüzeye parlak nesne yaklaştığında, yerel merkez aynı kalsa da çevrede iki farklı renk doğrultusu bulunduğuna ilişkin katsayı 0’dan 0,942’ye çıkıyordu. R42 ikinci koordinat sistemi olarak RGB/(0,12 + parlaklık) kullanıyor. Bu dönüşüm düz renk geçişini yine bir doğru üzerinde tutarken karanlıktaki renk farklarını büyütüyor. İki ölçümün büyük olanı kullanılıyor. Uzmanların girdisi ve R39’un tüm öğrenilmiş katsayıları aynı kaldı. R42, R39’un eğitimini ve bu yeni çıkarım hesabını birlikte kullanıyor.

* [10.080 P1 kesiti](geometry/evidence/r42-geometry.json.gz), iki yönde 18 basamak ve hareketli ince çizgiler her iki aktarımda geçti. Artık açık ve koyu tepe sıfır. Bu kontrolün hedefi X=T.
* [Sekiz yüzeyde](temporal/evidence/r42-temporal.json.gz) ilk, ikinci, 3–6 ve 7+ yaşta ileri ve ters iz ortalamaları sıfır. [Koyu sahnenin ek pozlama taramasında](temporal/evidence/exposure.json.gz) iki nesne rengi ve iki kodlamayla 32 koşulda da 0,001 üstünde çözümsüz iz kalmadı. Bu ek tarama tek aile.
* Fiziksel Light32’de ikinci yaş ileri iz 0,001921, G32’de 0,000046. Ters iz 0,000902 ve 0,000062. 2→3 yüzey sıçraması 0,021291 ve 0,018361. Özellikle fountain-0 ve bottle-0 izleri kaldı. ray2’de ilk yaş ileri iz 0,001149, G32’de 0,000744. İkinci yaş ters iz 0,000145 ve 0,000036. Bu yüzden C kaldı.
* [Bağımsız kesitlerin](temporal/evidence/r42-frame.json) 4/33’ü uyuşmadı. En büyük fark FP32’de 0,488783, 71 ekran kodu. [Tam kare ölçerini paylaşan karolarda](evidence/r42-tile.json) 33 görüntünün iki aktarımında fark sıfır. Bağımsız kesit başarısızlığı saklandı.

## Sonraki adaylar ve oyun kararı

* R43 ve R44 için altı malzeme eşit örneklendi. R44 ayrıca en çok gerileyen gruba göre güncellendi. ray2 genel hataları 0,035449 ve 0,035091, taş hataları 0,032946 ve 0,032104 oldu. İkisi de R42’nin gerisinde.
* R45 ve R46’da karışım hedefi, yalnız eğitim karelerinde iki uzmanın dokuz ağırlıkta hesaplanmış fiziksel hatasından üretildi. R46 ayrıca nesnesiz ikizi kullandı. R45 ray2 ilk yaş ileri izi 0,000158’e düşürdü. Light32’de ikinci yaş izi 0,001265 kaldı. İki aday da yeni hareketli yüzeylerin ters iz alanında kaldı. [Canlı R46 karşılaştırmasında](light46game/KULLANIM.md) beş adayın 45 ölçer değerinin tamamı sıfıra sınırlandı. Oyun görüntülerinin CPU çıktıları her kamera anında aynıydı.
* R47 ve R48 doğrudan o sırada etkin olan film kolunu değiştirdi. R48’de ayrıca fiziksel rengi değişmeyen piksel kaybı kullanıldı. [Canlı R48, aynı X üzerinde R42 ve R47](light48game/KULLANIM.md). R47’nin T hatası 0,019466, R42’nin 0,020057, R48’in 0,019520. L için sırasıyla 0,007887, 0,006521 ve 0,008067. Işığın değişmediği bölgede N hatası R42’de 0,000401 iken R47’de 0,001480 ve R48’de 0,001630 oldu. R47 ve R48 sekiz hareketli yüzey kontrolünü geçseler de fiziksel dizilerdeki kusurları gidermediler. Işığı olmayan alanda daha az hata yapan, tüm kurulum zinciri sınanmış R42’yi deneme paketi olarak korudum.

## R49–R52 ve ışık kararının sınırı

[İz ayrıştırması, erişilebilir hata ve son dört eğitim](factor/README.md). R42'nin Light32 ikinci yaş ileri izi, yalnız sahne genelindeki karışım kararı eşlenince 0,001921’den 0,000025’e indi. Bu tanı nesnesiz ikiz gerektirir. Çalışma zamanında tek görüntü var. İki sabit uzmanın hedefi bilen en iyi kare başına karışımı bile taşta 0,027855 verdi. S32’deki 0,024312’ye ulaşamadı.

* R49 ve R50’nin ölçerini tam kare örnekleriyle eğittik. R49’un taşta K değeri 0,611. R50’nin Light32 ikinci yaş ileri izi 0,000545'e indi. G32’de 0,000046. [Canlı R50](light50game/KULLANIM.md) iki Fence karesinde doğrudan kola kısmen geçti. T hatası her ikisinde de arttı.
* R51 ve R52, doğrudan kolu değiştiriyor. S32 yalnız eğitimde, fiziksel hedefe yaklaşan ve taşmayan örnekte yardımcı hata sınırı sağladı. R52’de metal K 1,121, taş 0,765, hareketli 0,855. En kötü ray2 ailesi prism-0, kayıp +0,012077. [Canlı R52](light52game/KULLANIM.md) ile eşli R42, R49, R51 ve R52 CPU çıktıları dokuz karede de aynıydı. Bu karelerde doğrudan kolun ağırlığı sıfır. İki oturumun hataları birbiriyle karşılaştırılmadı.
* [Doğrudan kolu tek başına sınama](force52/KULLANIM.md) için yeni bir oyun oturumunda R52 normal çalıştı. Sadece iki ek CPU hesabında karışım oranı 1 yapıldı. İki lambalı T hatası normal R52’de 0,019085, tam doğrudan R49’da 0,041848 ve tam doğrudan R52’de 0,040016 çıktı. Bu dokuz sahne anında doğrudan kolu zorlamak sonucu kötüleştirdi.
* Ana paket değişmedi. R42'nin kurulum, yeniden açma, geri alma ve sunum ölçümleri yalnız R42 için geçerlidir. [R50 ile R52’nin kesintiden dönme sonuçları](factor/restart.json) her iki eğitimde 400. adımdan başlayan denemenin 1.200. adımda aynı ağırlığı verdiğini gösteriyor.

## Kanıtın kapsamı

[Otomatik sonuç](state.json) ve [komutlarla ağırlık kimliğinin bağları](candidate.json). A ve D geçti. B, C ve E kaldı. F’nin iki kararı ile G ölçülmedi. H belirsiz. Açık ölçümler aday eleyebilir. Olumlu kalite kabulü için bağımsız, önceden kilitlenmiş sınav gerekir. Yeni kör sınav açılmadı.

* Linux’ta [easy → fence → easy ve yeniden kurulum](evidence/r42-cycle.json) sırasında 666 etkin oyun karesi, sıfır atlama, üç süreç ve 24 seçilmiş sunum kaydı var. 18 etkin örneğin merkezinde en az 3.729 görünür değişim ve bağımsız C++ hesabından en çok bir RGB8 kodu fark görüldü. X11 P yalnız RGB ölçer, P alfası 255 doldurulur. Sekiz [geçersiz ağırlık](evidence/r42-negative.json) açık hatayla kapalı duruma döndü. Kaldırmanın ardından ayrı özgün kopyada farklı iki an görüldü. Yeniden kurulumun özeti aynı çıktı.
* [Yüksek çözünürlükte](high/R42.md) iki ayrı boyda dört kısa tanı rotası geçti. 22/22 sunumda RGB ve giriş/çıkış alfası, 18 etkin merkezde CPU eşliği denetlendi. Erken açılıştaki karanlık görüntü ve geç küçültmede farklı boyda yakalanan Z/P olumsuz örnekleri saklandı. Taa ve yüksek çözünürlük istemcileri aynı ağırlıkla hazırlanmış ayrı tanı ikilileridir.
* [Tam çözünürlüklü 16 sabit geliştirme karesinde](field/native42.md) tüm piksellerin MAE değeri 1080p’de 0,021292’den 0,019667’ye, 1440p’de 0,021294’ten 0,019896’ya indi. İki boyda da sekiz ailede ortalama düştü. Ten ve siluet sekizinde de hafif kötüleşti. Metalde sekizin dördü iyileşti. Burada S32 ve G32 yalnız eşli iç piksel örneklerinde ölçüldü. Bu CPU deneyi oyun hızı veya hareket sınavı sayılmadı.
* [C++ ve Vulkan](evidence/r42-parity.json) katmanları, ham artık, son değer ve 96 tekrar toleransları geçti. Neverball’da OpenGL çalıştı. Vulkan ve OpenGL yazılım üzerinden işlendi. Fiziksel AB/BA, 60 FPS ve p99, doğrudan giriş gecikmesi, GPU ve kuyruk süresi, VRAM, mikro takılma ve iki ayrı 1.800 saniye kararlılık kanıtı yok.
* [Temiz kopyada yeniden eğitim](evidence/reproduce42.json) önceki R17 ve R25’ten başlıyor. [Önceki testler](evidence/legacy.txt) A1’de 43, G2’de 91, S32’de 75. İlk denemede atlanan sanal ekran testi ayrı oturumda geçti. [İzleyicide](evidence/viewer42.json) bir gerçek oyun kaydı ve dört kontrolle 186 kare doğrulandı. Kullanıcı oyu alınmadı.
* Yetkili Silver çalıştırıcısı ile eşli R/R2, hedef kartlı Windows oturumu ve başka izinli yalıtılmış ticari oyun kopyası yok. Gerçek yüz kimliği, Silver benzerliği ve oynanabilirlik doğrulanmadı. [Devam komutu ve haricî kayıtlar](DEVAM.md).
