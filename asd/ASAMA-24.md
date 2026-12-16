# 24. aşama · Tek hazırlıkla sekiz grafik ayarı

16 Aralık 2026 · [Windows koşusu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49743965925) · [Örnek işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49743965925/job/153239033269) · [Kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/dd15d9a8cbd05637cebf37ef6ae6c14d9a9e4c1b/asd) · [Komut ve sonuç kaydı](kanit/49743965925-AA.txt) · [Ana rapor](RAPOR.md)

**Evet.** Kullanıcının hangi ayarı seçeceğini bilmeden, sınırları bilinen sekiz olasılığı aynı SODB’ye yazdık. Her AMD hedefi için tek bir PSDB derledik. RDNA 4, 3 ve 2’de 88 grafik durumunun 88’i de bağımsız WARP kayıtlarından derlenen karşılıklarıyla eşleşti.

İki küçük sahnede doğrudan oluşturulan ve SODB’den geri okunan grafik durumları aynı pikselleri üretti. WARP, AMD PSDB’sini kullanmadı. Gerçek sürücü isabeti, FPS, kare süresi, takılma azalması ve Lemmylevni uyumluluğu bilinmiyor.

## Hangi belirsizliği çözebildik?

[23. aşamada](ASAMA-23.md) doğru shader’ları seçmiş olsak bile tek renk biçimini yanlış varsaymak 11 durumun tamamını kaçırmamıza yetti. Bu kez tek biçimi tahmin etmek yerine sınırlı sayıdaki olasılıkları tek seferde derledik.

| Hedef biçimi | Kod | 1 örnek | 4× MSAA |
|---|---:|---:|---:|
| RGBA8 UNORM | 28 | 11/11 | 11/11 |
| RGBA16 FLOAT | 10 | 11/11 | 11/11 |
| RGB10A2 UNORM | 24 | 11/11 | 11/11 |
| BGRA8 UNORM | 87 | 11/11 | 11/11 |
| RGBA8 sRGB, bilerek hariç | 29 | 0/11 | Denenmedi |

Tablo, 88 durumlu tek hazırlığın kapsamını gösteriyor. Yalnız RGBA8 UNORM ve 1 örnek birleşimi [Microsoft örneğinde](https://github.com/microsoft/DirectX-Graphics-Samples/tree/f07dd946f12850a735847a3eff51e1245a2327aa/Samples/Desktop/D3D12PipelineStateCache/src) kullanılıyor. Kalan yedi birleşim ve sRGB kontrolü araştırma için oluşturuldu. Microsoft uygulaması açılmadı. Kök imzası, iki giriş düzeninin fiziksel tarifi ve diğer sabit grafik ayarları kaynak kodundan biliniyordu. Değiştirilenler renk biçimi, örnek sayısı ve ona bağlı çoklu örnekleme alanıydı.

**Sınır.** Hazırlığın dışında kalan sRGB denemesinde üç hedefin her birinde 0/11 anahtar ve 0/22 derlenmiş değer eşleşti. Dolayısıyla sonuç yalnız tanımlı sekiz ayarı kapsıyor. Bu veri belirli bir oyunun ilk açılışta istenen bütün grafik durumlarını önceden bildiğimizi göstermez.

## Kurulumda tek seferin maliyeti

En güncel Windows koşusunda alınan değerler aşağıda. Her satır ayrı bir deneydir. 88 durumun tümünü içeren dosya, daha küçük üç dosyaya gerek duymuyor.

| Hazırlık | SODB bayt | RDNA 4 bayt / sn | RDNA 3 bayt / sn | RDNA 2 bayt / sn |
|---|---:|---:|---:|---:|
| Özgün 11 | 495.616 | 147.456 / 0,1233 | 155.648 / 0,1344 | 167.936 / 0,1308 |
| 2 biçim, 22 | 495.616 | 241.664 / 0,1352 | 266.240 / 0,1359 | 286.720 / 0,1410 |
| 4 biçim, 44 | 503.808 | 425.984 / 0,1438 | 475.136 / 0,1470 | 520.192 / 0,1559 |
| 4 biçim × 2 örnekleme, 88 | 512.000 | 823.296 / 0,1751 | 888.832 / 0,1806 | 974.848 / 0,1909 |

RX 9070 XT’nin ait olduğu RDNA 4 hedefinde 11’den 88 duruma çıkınca PSDB boyutu 144 KiB’den 804 KiB’ye çıktı. Tek koşuda iki AMD derleyici işlemi arasındaki süre farkı 51,8 ms. Önceki Windows koşusunda aynı iki değer 0,1245 ve 0,1715 saniyeydi. Bunlar küçük bir örneğin işlem süreleridir. Bir oyunun bekleme süresine veya oynarken önlenecek takılmaya dönüştürülemez.

88 durumluk SODB yazımı 0,0866 saniye sürdü. Yazım, SDK denetimleri, WARP’ta yeniden oluşturma ve üç hedefin derlemelerini birlikte içeren bölüm 0,7980 saniye sürdü. Kaynakların indirilmesi, HLSL derlemesi, bağımsız referans toplama ve piksel kontrolleri bu süreye girmedi. 22, 44 ve 88 durumlu adayların derlemelerinde reddedilen PSO sayısı sıfır.

## Doğruluk nasıl sınandı?

1. [Girdi kontrolü](aa_profile.py), [önceki iki Windows kaydından](ASAMA-23.md) sabitlenmiş 13 DXIL programını, 212 bayt kök imzasını ve beklenen 19 kaynak dosyasını doğruladı. Girdi sırasını değiştirince plan aynı kaldı. 42 eksik, değiştirilmiş veya tutarsız girdi reddedildi. Bu denetim laboratuvar girdilerine özeldir. Bir ticari oyunu tanımaz.
2. [Planlayıcı](phase24.py) giriş ve çıkış imzalarından 11 shader çifti seçti. Grupları `StorePipelineStateDesc` ile yazdı. Daha sonra karşılaştırmak için tüm aday SODB ve PSDB dosyalarının özetlerini aldı. Z deneyi aynı CI işinde daha önce çalışmıştı. AA planlayıcısı Z’nin WARP kaydını okumadı. Yeni karşılaştırma kayıtları adaylar sabitlendikten sonra oluşturuldu.
3. [Bağımsız C++ çağrıları](z_ref.cpp) sekiz profil ve ek sRGB kontrolü için WARP durumlarını doğrudan oluşturdu. Dört ek kayıtta, efekt numaralarının ikili gösteriminden belirlenen farklı alt kümeler kullanıldı. Her kayıttan boş cihaz denemesinde de görülen iki özel grup çıkarıldı. Deney sonrasında `d3dconfig apps` çıktısı boştu.
4. Ham tanımlar, SODB’nin seçili alanları, SDK’nın yazdığı grup adı ve sürüm, AMD anahtarı ve ona bağlı iki değer karşılaştırıldı. Dört ek kayıt, efektleri anahtar sırasına güvenmeden ayırt etti. Büyük dosyada hedef başına 88/88 grup, 88/88 anahtar, 176/176 değer eşleşti. Aynı anahtara indirgenen ayrı aday sayısı sıfırdı. [Önceki bir deneyde](ASAMA-18.md) bu sayı sıfır değildi.
5. [Yeniden okuma kodu](aa_replay.h) büyük SODB’nin geçici bir kopyasını SDK üzerinden açtı. Her satır için beklenen grup ve sürümle tekil anahtarı buldu. `FindPipelineStateDesc1` ile durumu aldı ve WARP üzerinde yeniden oluşturdu. [Çizim kodu](aa_draw.h) aynı cihazda bu durumu ve doğrudan oluşturulan durumu ayrı ayrı çizdi. Renk tamponlarını CPU’ya okuyarak hem C++ hem Python tarafında karşılaştırdık. MSAA için çözülmüş görüntü karşılaştırıldı. Alt örnekler tek tek okunmadı.

### İkinci sahne neden gerekliydi?

[İlk Windows koşusunun](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49743448888/job/153237324453) [kısa kaydında](kanit/49743448888-AA.txt) 88 görüntü eşleştiği hâlde her ayarda yalnız 10 farklı sonuç vardı. İki efekt aynı görüntüyü verirse yanlış bağlanmaları da fark edilmeyebilirdi.

İkinci koşuda aynı sahne ve aynı görüntü özeti tekrar üretildi. Birbirine benzeyenler efekt 2 (Blit) ve efekt 5 (EdgeDetect) çıktı. [Kenar bulma shader’ı](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/Samples/Desktop/D3D12PipelineStateCache/src/EdgeDetectPixelShader.hlsl) komşularına 0,001 doku koordinatı kadar kayarak bakıyor. 64×64 dokuda bu 0,064 doku elemanı eder. İlk düzende piksel merkezlerinin en yakın doku sınırına uzaklığı en az 0,343 eleman. Nokta örnekleme altında komşu sorguları aynı elemana denk geliyordu.

Doku desenini ve üçgenin doku koordinatlarını değiştirdik. [Bağımsız yerel hesap](kanit/aa-yerel.txt) tek örnekleme modelinde 1.568 pikselin 382’sinde farklı bir komşuya ulaşılabileceğini gösterdi. Bu sayı görüntüsü değişen piksel sayısı değildir.

| 64×64 görüntü deneyi | Doğrudan ve SODB üzerinden eşleşme | Her ayarda farklı efekt görüntüsü |
|---|---:|---:|
| İlk sahne | 88/88 | 10/11 |
| İkinci sahne | 88/88 | 11/11 |
| İki sahne birlikte | 176/176 | 11/11 |

352 çizimin oluşturduğu 176 görüntü çifti üzerinde 720.896 piksel konumu karşılaştırıldı. Fark sıfır. Her karşılaştırmanın tek tarafındaki toplam veri 3.604.480 bayt. İki yol aynı WARP cihazını, sahne verisini ve kök imzasını kullanıyor. Bu ölçüm bir oyunun ya da başka bir çizim motorunun görüntü kalitesine dair sonuç vermiyor.

Son olarak ikinci sahnede Blit ve EdgeDetect durumlarını kasıtlı olarak değiştirdik. RGBA8 1× için ilk yanlış çizimde program `AA mismatch mode=0 effect=2 slot=8` ve `AA readback mismatch` ile durdu. Günlükteki `rc=1` bu beklenen olumsuz kontroldür. Eşleme geri alındı. Ana denetim başarılı oldu. Bu olumsuz kontrol bir çift ve bir ayarla sınırlı.

## Ortam ve yeniden üretim

- [İş akışı](../.github/workflows/asd.yml) yalnız `arastirma/asd` dalında, `windows-2025` üzerinde. Örnek işinde Windows Server 2025 yapı 26100, Intel Xeon Platinum 8573C, Microsoft Hyper-V Video, Microsoft Basic Render Driver, MSVC 19.52.37029 ve Windows SDK DXC 10.0.26100.0 kullanıldı.
- [A0 paketleri ve lisansları](RAPOR.md) geçerli. Agility SDK 1.621.0. AMD 32.0.32029.2010 ile RDNA 4 ve RDNA 3, ABI `9007201353795546`. AMD 32.0.21045.29003 ile RDNA 2, ABI `9007200633975115`. Kaynak örneğin MIT bildirimi [NOTICE](NOTICE) içinde. Yeni bir haricî paket eklenmedi. [Günlük](kanit/49743965925-AA.txt) kaynak dosyaları ve araçlar için özetleri içeriyor.
- `sample` işinde `packages.py`, `call asd\build.cmd p4`, `call asd\build.cmd z-ref`, `phase23.py` ve `phase24.py` bu sırayla çalışır. Python betikleri geçici dizinde `python -u "$env:GITHUB_WORKSPACE\asd\phase24.py"` biçiminde çağrıldı. Derlemede mevcut akış yapısının hizalaması için MSVC C4324 uyarısı görüldü.
- [Yerel kontrollerde](kanit/aa-yerel.txt) 16 kayıt biçimi/örnekleme birleşimi ve 1.000 sembolik anahtar dağılımı denendi. 3.000 bozuk eşleme reddedildi. Bunlar Windows sonuçlarından ayrı mantık testleridir.

### İki Windows imajında tekrar

[İlk ana iş](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49743448888/job/153237324944) MSVC 19.52.37029 ile, [ikinci ana iş](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49743965925/job/153239034064) 19.52.37032 ile geçti. Böylece [22. aşamada](ASAMA-22.md#derleyici-değiştiğinde) açık kalan yeni imaj doğrulaması tamamlandı. Her koşuda ana işin 53 ve örnek işinin 9 adımı başarılıydı. Örnek işleri kendi makinelerinde çalıştı. İki derleyiciyle tekrar doğrulanan bölüm ana iştir.

[Karşılaştırma kaydında](kanit/aa-msvc.txt) iki sürümün SODB özetleri ve 12 profil/hedef birleşiminin içerik ve grup özetleri eşleşiyor. İki farklı laboratuvar EXE’si kendi izin kaydıyla kabul edildi. Her iki koşuda da tanınmayan EXE engellendi, 12 doğru eşleşme kabul edildi, 132 yanlış eşleşme ve 240 olumsuz kontrol beklendiği gibi reddedildi. J, M, K4 ve K5 sonunda bekleyen temizlik işareti kalmadı.

## Ürün kararı

**Bilinen bir uygulamada az sayıda ayar belirsizse birden fazla olasılığı kurulum sırasında hazırlamak teknik olarak mümkün.** Bu çalışma sınırları bilinen bir olasılık kümesini ele alıyor. Tüm ayarların bir oyunda gerçekten böyle listelenebileceğine dair veri sağlamıyor.

Gerçek oyun için ilk ihtiyaç, ilk açılıştan önce erişilebilen ve sürümle eşleşen PSO kaynağı. [Epic’in ASD rehberi](https://dev.epicgames.com/documentation/unreal-engine/generating-a-state-object-database-for-advanced-shader-delivery) grafik durumlarını PSO önbelleğinden alıyor. Sonraki karar için [ASD](https://learn.microsoft.com/en-us/windows/win32/direct3d12/advanced-shader-delivery) önbelleğinin gerçek sürücüde kullanımı ve kare sürelerine etkisi ayrı ayrı doğrulanmalı. Sadece DX12 ve yerleşik yükseltici tespitiyle düzeltmenin etkin olduğunu göstermeyi önermiyorum.

Bu aşamada gerçek oyun, ürün kodu, kurucu veya kullanıcı bilgisayarı kullanılmadı. AA, D3DSCR kaydı oluşturmadı. Önceki laboratuvarın kendi geçici Windows kayıt denetimleri ana işte kaldı. Yeni kullanıcı kiti veya sürüm hazırlanmadı.
