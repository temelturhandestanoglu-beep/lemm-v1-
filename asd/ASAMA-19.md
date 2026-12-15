# ASD araştırması · Shader kimliğinden karma SODB’ye

16 Aralık 2026 · [Windows CI](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49672621933) · [Sınanan kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/b7fab02dd6f5d8ad0366ffd48eff7400d21dd1ce/asd) · [Komutlar, SHA-256 ve sonuçlar](kanit/49672621933-U.txt) · [Yerel kontrolün kodu ve çıktısı](kanit/u-yerel.txt) · [Ana rapor](RAPOR.md)

**Güvenilir bir kimlik listesi ve uygun shader baytları verildiğinde, oyunu çalıştırmadan karma bir SODB üretebildik.** Tam sentetik girdideki 64 grafik ve 16 compute durumu, üç AMD hedefinin her birinde WARP referansıyla aynı 80 derlenmiş anahtarı ve 160 değeri verdi. Oyuncunun kurulumunda bu girdileri otomatik olarak bulabildiğimizi henüz göstermedik.

## Oyunu açmadan sağlanabilecek girdiler

[Epic’in ASD kılavuzu](https://dev.epicgames.com/documentation/unreal-engine/generating-a-state-object-database-for-advanced-shader-delivery) kaynak koddan üretilen aracı ve Windows için hazırlanmış SM6 derlemesini anlatıyor. Araç kullanılabilir shader kütüphanesinden compute programlarını toplayabiliyor. Grafik durumlarını almak için ayrıca PSO önbelleği gerekiyor. Kılavuzda tarif edilen geliştirici klasörünün her oyuncunun kurulumunda bulunacağı varsayılamaz. Burada Epic’in aracını çalıştırmadık.

| Bulgu | İlk açılıştan önce verilecek karar |
|---|---|
| Doğru sürüm için kaynağı doğrulanmış hazır SODB | Önce kimlik, hedef ve kapsam denetlenir. Yeniden shader eşleştirmeye gerek olmayabilir. |
| Uyumlu, erişilebilir shader verileri ve aynı sürümün grafik önbelleği | Doğrulanabilen grafik kayıtları ile compute adayları hazırlanabilir. Bu çalışmada sınanan yolun sentetik karşılığı budur. |
| Yalnız shader verisi | Geçerli kök imzası üretilebilen compute adayları değerlendirilir. U grafik ayarı tahmin etmez. |
| Yalnız `.stable.upipelinecache` | Eşleşen shader baytları eksikse hazır grafik kaydı sayılmaz. |
| Yalnız `.shk`, `.spc` veya sonradan kaydedilen `.rec.upipelinecache` | İlk ikisi derleme sürecine ait. Oynanış kaydına bağımlı hazırlık ilk açılış hedefini karşılamıyor. |
| Yalnız `.pak`, `.utoc`, `.ucas` görülüyor | Kullanılabilir veri doğrulanamadı. Bu dosyalar açılmadı ve içerikleri hakkında çıkarım yapılmadı. |

Bu tablo bir kaynak seçim önerisi. U, bilgisayarda dosya arayan bir araç veya kurucu içermiyor. DX12 çalışması, yükseltici bulunması ve dosya adları tek başına uygunluk ölçütü olamaz. [Epic’in önbellek üretimi](https://dev.epicgames.com/documentation/en-us/unreal-engine/manually-creating-bundled-pso-caches-in-unreal-engine) ile [paketleme seçenekleri](https://dev.epicgames.com/documentation/en-us/unreal-engine/project-section-of-the-unreal-engine-project-settings) bu ayrımı açıklıyor.

## U · Önceki deneyden farkı

[D deneyinde](ASAMA-4.md) sentetik önbellek anahtarını DXIL üzerinden hesaplıyorduk. Bu kez anahtarlar program baytlarından bağımsız üretildi. Bilinen bir kimliğe uygun aşama ve içerik özetini bağlayan bir listeyi deneyin üreticisi sağladı. Doğrulayıcı bu listeyi okuduğu tablodan çıkarmıyor. Gerçek bir oyun için böyle bir güven kaynağını henüz belirlemedik.

1. [Üretici](u_fixture.py), [E deneyindeki](e_shaders.py) kök imzası gömülmemiş 16 vertex, 16 pixel ve 16 compute shader’ı kullandı. 48 programı, her biri ayrı bir kimliğe sahip olacak şekilde karıştırdı. Her grafik çifti için ikisi derinlik bilgisi kullanan dört ayar seçildi. Bunlar 64 farklı grafik durumu oluşturdu. Üretici ayrıca v28 biçiminin dar bir alt kümesinde bir önbellek hazırladı.
2. [Okuyucu](u_library.py), sürüm 2 düzenindeki altı tabloyu, sayıları, sınırları, kimlikleri ve veri aralıklarını doğruladı. Kimlik alanı 20 bayt. Sabitlenen CUE4Parse kodu UE 5.8 ve sonrası için sekiz baytlık kimlik okuyan ayrı bir yol içeriyor. U o yolu veya tüm UE sürümlerini kapsamıyor. Bu örnekte bir harita bir programa karşılık geliyor. Her kayıt bitişik, sıkıştırılmamış, doğrudan bir DXIL kapsayıcısı taşıyor. Gerçek UE verilerindeki önek, ek veri, sıkıştırma ve farklı düzenler bu deneyin dışında. [Aşama numaraları](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/RHI/EShaderFrequency?lang=en-US) ile DXIL içindeki program türü ayrıca karşılaştırıldı.
3. [İkinci okuyucu](UCheck.cs), sabitlenmiş iki CUE4Parse kaynak dosyasını geçici bir test ortamında kullandı. C# ve Python tarafında sırasıyla shader kimliği, aşama baytı ve programın SHA-256 özeti aynı sırayla birleştirilip özetlendi. Tüm motoru veya oyun arşivini çalıştırmadık.
4. [İmza üretimi](u_roots.h) yalnızca eşleşmiş shader baytlarını aldı. DXC ile kaynak bağlamalarını okuyup [E’nin sınırlı kuralıyla](phase5.h) kök imzası oluşturdu. Bu kural yoğun, sıfırdan başlayan `space0` bağlamaları ve sabit bir donanım profiliyle sınırlı. Kök imzaları daha sonra referansın C# yoluyla ürettiği imzalarla karşılaştırıldı.
5. [U deneyi](phase19.py), grafik ve compute tanımlarını aynı veritabanına `StorePipelineStateDesc` ile yazdı. Eksik dosyalar yüzünden çözülemeyen bilinen kayıtlar ayrı sayıldı. Tutarsız kimlik veya geçersiz yapı saptandığında üretim duruyor. Her adayın SODB ve üç PSDB dosyası özetlendikten sonra bu deneye ait WARP referansları alındı. Üretici ile WARP aynı sentetik durum listesini kullanıyor. Test yalnızca verilen tanımların doğru çevrildiğini sınar.

## Windows sonuçları

Windows Server 2025 Datacenter, yapı 26100, `windows-2025` görüntüsü `20261207.335.1`, AMD EPYC 9V45, Hyper-V Video, WARP ve .NET SDK 10.0.404 kullanıldı. Agility SDK 1.621.0 ve AMD derleyici eklentileri 32.0.32029.2010 ile 32.0.21045.29003 çalıştı. Tohum `14197144265791700894`, v28 verisi 33.802 bayt, sentetik v2 tablosu ve programları 212.668 bayt. Kaydedilen tohumla v28 verisi ayrıca üretildi ve SHA-256 özeti doğrulandı.

Aşağıda her satır ayrı bir SODB. Son iki sütun WARP referansıyla ortak anahtar sayısını ve beklenen sayıyı veriyor. PSDB sonuçları RDNA 4, 3 ve 2 için ayrı ayrı aynı çıktı. Bu karşılaştırma, sürücü isabeti ölçmez.

| Veri durumu | Grafik | Compute | Toplam | Kullanılan shader | SODB anahtarı | AMD PSDB anahtarı |
|---|---:|---:|---:|---:|---:|---:|
| Tam giriş | 64 | 16 | 80 | 48 | 64 / 80 | 80 / 80 |
| Bir VS ve başka bir çiftin PS’si eksik | 56 | 16 | 72 | 44 | 56 / 72 | 72 / 72 |
| Derinlik biçimi bilinmiyor | 32 | 16 | 48 | 48 | 32 / 48 | 48 / 48 |
| Grafik önbelleği yok | 0 | 16 | 16 | 16 | 0 / 16 | 16 / 16 |

**Compute için açık fark sürüyor.** Yalnız compute satırında doğrudan API ile kaydedilen ve WARP çalıştırmasından yakalanan SODB anahtarlarının hiçbiri eşleşmedi. Buna karşılık derlenmiş çıktıların 16 anahtarı ve bağlı 32 değeri üç hedefin her birinde eşleşti. [E deneyinde](ASAMA-4.md) de gözlenen ham anahtar farkının nedeni bilinmiyor. Buradan fiziksel cihazda 16 isabet olacağı çıkarılamaz.

Tam girdide 32 grup için üretilen kök imzaları başvuru imzalarıyla bayt düzeyinde eşleşti. Bunların 24’ü farklıydı. Eksik girişte iki farklı çiftten birer shader çıkarıldığında o çiftlerin kalan iki shader’ı da eşleri olmadan kaldı, dolayısıyla 46 program mevcutken 44’ü kullanıldı. Sekiz grafik durumu atlandı. Derinlik bilinmeyen deneyde yalnızca derinlik testi kapalı 32 kayıt tutuldu. Hiçbir grafik listesi verilmediğinde 16 compute programı korunabildi.

[S ve T](ASAMA-18.md) aşamalarında farklı grafik tanımlarının aynı derlenmiş anahtarı verebildiğini görmüştük. Bu yüzden U, grafik tanımlarının 764 baytlık kayıtlarını, saklanan grafik alanlarını, shader baytlarının özetlerini ve türetilen kök imzalarını da denetliyor. Her AMD anahtarı için iki değer türü ve içeriklerin SHA-256 özetleri eşleşmek zorunda. Karşılaştırma aynı hedef içinde yapılıyor. Bağımsız WARP kayıtlarına eklenen ikişer boş cihaz kaydı karşılaştırmada ayrıldı.

### Boyut ve derleme maliyeti

Hedef sütunlarında PSDB boyutu bayt, derleyici süresi saniye cinsinden gösteriliyor. Her hücre tek derleme işlemi. İndirme, tarama, hazırlık ve kayıt süresi dahil değil.

| Deney | SODB bayt | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|
| all | 704.512 | 679.936 / 0,1437 | 671.744 / 0,1453 | 831.488 / 0,1834 |
| missing | 684.032 | 598.016 / 0,1375 | 602.112 / 0,1511 | 745.472 / 0,1657 |
| unknown | 696.320 | 389.120 / 0,1334 | 389.120 / 0,1360 | 475.136 / 0,1711 |
| compute | 507.904 | 118.784 / 0,0683 | 118.784 / 0,0791 | 118.784 / 0,0725 |

Aday SODB’lerinde 216 girdi vardı. Dört ayrı WARP referansında 168 istek ile sekiz boş aygıt kaydı bulunuyordu. Toplam **392** kayıt WARP’ta yeniden oluşturuldu. Üç AMD hedefinde 24 işlemde **1.176** girdi derlendi. Her iki aşamada ret sayısı sıfır. Toplamlar aynı durumların farklı dosyalarda tekrarlanmasını içeriyor. Aday dosyalarının WARP karşılaştırmasından önceki ve sonraki özetleri eşleşti.

Windows’ta Python denetimleri 25 olumsuz koşulu beklenen nedenle reddetti. Bunların üçü güvenle üretilebilen bir aday bulunmamasıydı. Tablo sırası ters çevrildiğinde ve tablo ikiye ayrıldığında plan aynı kaldı. C# kontrolü 48 girişin tamamında Python ile aynı birleşik özeti verdi ve üç bozuk girdi sınamasını geçti.

## Yanlış eşleşme ve eksik veri

[Ek yerel deney](kanit/u-yerel.txt) yalnızca yapısal yer tutucular kullanıyor. Derleyiciye gönderilmedi. Aşağıdaki sayılar Windows sonuçlarından ayrı.

- 48 programdan tek eksik ve iki eksik olan tüm alt kümeler, derinlik biçiminin bilindiği ve bilinmediği koşullarda denendi. 2.352 planın her birinde beklenen shader’lar ve grafik ayarları ayrı ayrı doğrulandı.
- Aynı aşamadaki iki programın kimliğini değiştirmenin 360 olasılığı da özgün listeyle reddedildi. Bir kontrol olarak değişmiş tablodan yeni bir liste üretildiğinde 240 grafik değişiminin her birinde 64 grafik kaydı yine görünüyordu. Sekizer kayıt yanlış programı seçti. Bu, laboratuvar düzeninde yapılan kasıtlı bir değişiklik. Ticari oyunlardaki hata sıklığı bilinmiyor.
- 10.444 farklı kesik girdi reddedildi. 256 ayrı tohumda 1.024 geçerli planın kayıt sınırları ve 6.400 olumsuz koşul denetlendi. Bunlar tekrarları içeriyor.

## Ne zaman ürün denemesine geçilebilir?

İlk tercih, sürüm ve kaynağı doğrulanmış hazır SODB. Böyle bir kaynak yoksa ilk açılış öncesinde erişilebilen shader baytları, bunları doğru kimliklere bağlayan bağımsız bilgi, desteklenen kök imzası kuralları ve grafik için hedef oyunun gerçek PSO listesi aranmalı. Yanlış sürümde veya yalnızca dosya adına dayanarak önbellek oluşturulmamalı.

Mevcut mağaza kaydına dokunmadan önce [salt okunur Explorer sorgusu](https://microsoft.github.io/DirectX-Specs/d3d/ShaderCacheRegistrationAPI.html) değerlendirilebilir. Daha önceki [J deneyinde](ASAMA-10.md) WARP üzerinde Explorer oluşturulamamıştı. Sorgu çalışmadığında kayıt bulunmadığı sonucuna varılamaz. [SODB uygulama tanımı](https://microsoft.github.io/DirectX-Specs/d3d/StateObjectDatabase.html) da tek başına dağıtımın kaynağını kanıtlamaz.

Kapsamın genişletilmesi halinde önce izinli bir hedefte bu verilerin gerçekten varlığı doğrulanmalı. Ancak bundan sonra hazırlık açık ve kapalıyken aynı sahnelerde tekrarlı kare süresi ölçümü anlamlı olur. İlk oynanıştaki uzun kare sayısı ve 99. yüzdelik kare süresi karar için öncelikli. FPS, fiziksel isabet, stutter etkisi, uyumlu oyun oranı ve modla birlikte çalışma bu araştırmada bilinmiyor.

## Yeniden üretim ve atıf

[İş akışı](../.github/workflows/asd.yml) yalnızca `arastirma/asd` dalında çalışıyor. CI makinesinde `call asd\build.cmd p5` ve E deneyinden sonra geçici çalışma dizininde `python -u "$env:GITHUB_WORKSPACE\asd\phase19.py"` çalıştırıldı. U adımında D3DSCR kaydı oluşturulmadı. WARP yakalamalarında d3dconfig her seferinde sıfırlandı. Önceki adımlardaki geçici kayıtlar kendi temizlik testlerine tabi. Ürün kodu, menü, kurucu ve sürümler aynı kaldı.

[A0 paketleri ve lisansları](RAPOR.md) ile [NOTICE](NOTICE) geçerli. U için yeni ikili indirilmedi. CUE4Parse katkıcılarının Apache-2.0 lisanslı [FSerializedShaderArchive.cs](https://github.com/FabianFG/CUE4Parse/blob/cdfa8a2d2cb351331b017f15e0deeca53dc6ea6f/CUE4Parse/UE4/Shaders/FSerializedShaderArchive.cs) ve [FShaderCodeArchive.cs](https://github.com/FabianFG/CUE4Parse/blob/cdfa8a2d2cb351331b017f15e0deeca53dc6ea6f/CUE4Parse/UE4/Shaders/FShaderCodeArchive.cs) dosyaları [geçici doğrulama sırasında](u_check.py) boyut ve SHA-256 ile sabitlendi. Bu iki dış kaynak dosyası ve derlenen okuyucu depoya veya indirilebilir pakete eklenmedi. SCSKiller için [önceki GPL-3.0-or-later bildirimi](NOTICE) korundu. Komutlar ve özetler [kanıt dosyasında](kanit/49672621933-U.txt).
