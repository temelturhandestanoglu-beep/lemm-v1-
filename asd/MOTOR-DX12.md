# Oyun motorunda takılma · İlk istek ve tekrarlar

16 Aralık 2026 · Bağımsız DX12 deneyi

**Karar.** Tekrarlanan durumları önbellekten almak için çalışan bir örneğimiz var. İlk istekteki fark küçük ve her koşuda aynı yönde çıkmadı. Cronos’un oyunla birlikte gelen AMD kaydını öncelikli aday olarak inceleyelim. Gerçek oyun ve RX 9070 XT ölçümü olmadan ürünle bütünleştirmeye geçmeyelim.

[Windows ve Linux deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49775278707) · [Seçili günlükler ve büyük dosya deneyi](kanit/49775278707-motor.txt) · [İlk denetim](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49774648976)

## 1. İlk kez istenen grafik durumları

[Windows yazılım bağdaştırıcısında](engine/pipeline_warp.cpp) sekiz grafik ve dört hesaplama durumu kullandım. Dört piksel programının her biri RGBA ve BGRA biçiminde ayrı birer durum oluşturuyor. Her süreç aynı 12 durumu altı kez farklı sıralarda istiyor. Çizimler ve hesaplanmış değerler GPU komutlarıyla üretilip işlemcide beklenen sonuçla karşılaştırılıyor. WARP fiziksel bir AMD GPU kullanmıyor.

[Ayrı süreç deneyi](engine/restart.py) önce kendi kütüphanesini hazırlayan işlemi kapattı. 12.528 baytlık kütüphane yalnızca bu testin belleğinde tutuldu. Altı grupta yöntemlerin olası altı sıralaması da kullanıldı. Ölçülen 18 yeni sürecin altısı doğrudan oluşturma, altısı aynı süreçte oluşturulan 12 nesneyi saklama, altısı eski sürecin kütüphanesini yeniden açma yöntemini çalıştırdı. Her biri yeni bir cihaz oluşturdu. İşletim sisteminin ve sürücünün başka önbellekleri silinmedi.

| CPU süresinin ortancası | İlk 12 istek | Sonraki 60 istek | 72 isteğin toplamı |
|---|---:|---:|---:|
| Her istekte doğrudan oluşturma | 1,708 ms | 7,006 ms | 8,703 ms |
| 12 nesneyi bu süreçte saklama | 1,732 ms | 0,008 ms | 1,740 ms |
| Önceki süreçten D3D12 kütüphanesi | 1,638 ms | 0,120 ms | 1,759 ms |

Her sütun ayrı ayrı hesaplandı. D3D12 kütüphanesini açma süresi ilk ve toplam ölçümlere dahil. İlk kütüphaneyi üretme, işlem başlatma, veri aktarma, HLSL derleme, cihaz kurma, çizim, GPU tamamlanma ve doğrulama süreleri tablodaki CPU sürelerine dahil değil. Aynı işlemdeki ilk sırada çalışan tekil kontrolün 67 ms sonucunu karşılaştırmaya katmadım. Yeni süreçlerde yöntemler sırayla ilk konuma alındı.

- Kütüphanenin ilk 12 istekteki ortanca avantajı 0,0696 ms. Altı karşılaştırmanın dördünde daha hızlı, ikisinde daha yavaş. İlk kez görülen ve kütüphanede bulunmayan bir efekt bu yöntemle önceden bilinemez.
- Sonraki 60 istekte kütüphane için toplam CPU süresi %98,3 daha düşüktü. Bu yüzdede karşılaştırma tabanı her istekte tekrar nesne oluşturuyor. Gerçek motor kendi PSO nesnelerini zaten saklıyorsa ikinci bir katmanın aynı kazancı vermesi beklenmez. İstek sayısı, gerçek derleme sayısı ve takılma sayısı farklı ölçülerdir.
- Kütüphaneden 432 yükleme başarıyla sonuçlandı. Altı saklama sürecinde 360 doğrudan nesne kullanımı oldu. Üç kolda toplam 27.648 piksel ve 432 hesaplama değeri doğrulandı. Ayrı uyumsuzluk sınamasında 12 kasıtlı tanım değişikliğinin tamamı reddedildi ve doğru durum yeniden oluşturuldu.
- İlk turda birbirinden farklı 12 işin tamamı gerekliydi. Ayrı kapasite testinde 4 nesnelik sınır 72 oluşturma isteğini 52'ye, 12 nesnelik sınır 12'ye indirdi. [Nesne tablosu](engine/slots.h) yalnız bu uygulamanın sahip olduğu değişmez tanımları saklıyor. Yer dolduğunda veya kilit meşgulse normal oluşturma yoluna dönüyor. [Sekiz iş parçacığı, 200.000 istek ve 1.024 sıfırlamada](engine/test_slots.cpp) yanlış nesne dönmedi. Bu testler üçüncü taraf COM nesnelerinin paylaşılabileceğini kanıtlamaz.

[AMD RDNA rehberi](https://gpuopen.com/learn/rdna-performance-guide/) DX12 için pipeline library öneriyor. [Microsoft](https://learn.microsoft.com/en-us/windows/win32/api/d3d12/nf-d3d12-id3d12device1-createpipelinelibrary) aynı nesnenin eşzamanlı yüklenmesi ve kaynak verinin ömrü için özel koşullar belirtiyor. Deneyde kütüphane yüklemeleri tek iş parçacığında, kaynak baytlar kütüphaneden daha uzun ömürlü. Disk dosyası yazılmadı. Sürücü güncellemesi veya başka bir ekran kartına taşıma sınanmadı.

## 2. Bölge geçişinde geçici tamponlar

[İki kuyruklu WARP deneyi](engine/heap_warp.cpp) her bölgede altı geçici tampon istiyor. Sekiz bölgenin ortasında bir tamponun boyutu değişiyor. Aynı tanım, doğrudan komut ve kopyalama kuyruklarının ikisinde de tamamlanma, başlangıç içeriğinin tümüyle üzerine yazılması şartları sağlanınca tampon yeniden kullanılıyor. Çağrılar laboratuvarın kendi kaynaklarıyla sınırlı. Oyunun ayırdığı bir bellek bloğu elinden alınmıyor.

| Bir koşunun sonucu | Her seferinde oluşturma | Uygun tamponu saklama |
|---|---:|---:|
| Yeni geçici tampon | 48 | 7 |
| Yeniden kullanım | 0 | 41 |
| Oluşturulan tamponların birikimli tahsis boyutu | 6 MiB | 0,875 MiB |
| Aynı anda ayrılan en yüksek geçici tampon boyutu | 768 KiB | 768 KiB |
| Denetlenen veri | 6.030.336 bayt | 6.030.336 bayt |

Üç karşılaştırmanın tamamında sonuçlar eşleşti. Yeni tahsis sayısı %85,4 azaldı. Kaynak seçimi tamamlanmayı beklemiyor. Testin veri karşılaştırması her bölgenin sonunda iki yöntemde de kopyanın bitmesini bekliyor. Dolayısıyla bu, üst üste yüklenen birçok bölgeyi simüle etmiyor. Aralarda saklanan tamponlar daha uzun süre bellekte kalıyor. Gerçek VRAM miktarı, tahsis gecikmesi ve kare süresi ölçülmedi.

## 3. Cronos için somut girdi

[SteamDB tam oyun deposu](https://steamdb.info/depot/2101961/) 27089355 numaralı yapıyı ve 6337836464273459905 numaralı dosya listesini gösteriyor. Oyun dosyalarının kendisi alınmadı. Liste tek başına EXE'nin 2.0.0.0 olduğunu doğrulamıyor.

| Dağıtım | Görünen kayıt | Boyut |
|---|---|---:|
| Cronos tam oyun | Cronos_PCD3D_SM6_AMD.recorded.upipelinecache | 5,53 MiB |
| [Cronos Demo](https://steamdb.info/depot/3870691/) | Cronos_PCD3D_SM6_AMD.recorded.upipelinecache | 3,55 MiB |
| [SILENT HILL 2](https://steamdb.info/depot/2124491/) | SHProto_PCD3D_SM6.recorded.upipelinecache | 5,34 MiB |

Tam oyunla demo aynı dosya adını kullanıyor. Bu nedenle ad veya yaklaşık boyut otomatik profil seçtirmiyor. Tam oyundaki ITL ve NVD etiketli kayıtlar da ayrı tutuluyor. [Epic'in ASD aracı](https://dev.epicgames.com/documentation/en-us/unreal-engine/generating-a-state-object-database-for-advanced-shader-delivery) uygun kayıtlarla birlikte derlenmiş shader arşivlerini de gerektiriyor. Listede bir kayıt bulunması shader programlarının erişilebilirliğini, oyunun bu kaydı kullandığını veya ayrıca ASD oluşturulabileceğini kanıtlamıyor.

[Salt okunur denetleyici](engine/ue_inputs.py) seçilen yerel Content klasörü ve PipelineCaches/Windows altındaki açık dosyaları inceliyor. Paketleri açmıyor. İmzalı bir oyun kataloğu olmadan sürüm onayı vermiyor. Desteklenen arşiv alt kümesi v2, 20 bayt kimlik ve sıkıştırılmamış yalın SM6 compute kapsayıcılarını içeriyor. Sıkıştırılmış, önekli, sınırı aşan veya tanınmayan veriler ayrı sayılıyor. Arşiv türü belirlenemediğinde derleyiciye girdi gönderilmiyor.

Ayrıntılı incelemede [v28 dizin okuyucusu](engine/ue_index.py) 8 MiB dosya sınırı içinde dosya özeti, ortak kimlik, grafik, hesaplama, ışın izleme sayıları ve varsa ilk kullanım istatistiklerini çıkarıyor. Bu mod durum nesnesi üretmiyor. Tamamı sıfır istatistikler ilk kare kullanımına yazılmıyor. Çok sayıda bağlama, aynı shader'ın yeniden derlendiği anlamına gelmiyor. Düzen başvurusu [CUE4Parse başlık](https://github.com/FabianFG/CUE4Parse/blob/cdfa8a2d2cb351331b017f15e0deeca53dc6ea6f/CUE4Parse/UE4/Shaders/PSOPipelineCache/FPipelineCacheFile.cs) ve [dizin yapısı](https://github.com/FabianFG/CUE4Parse/blob/cdfa8a2d2cb351331b017f15e0deeca53dc6ea6f/CUE4Parse/UE4/Shaders/PSOPipelineCache/FPipelineCacheFileFormatTOC.cs).

Windows ve Linux'ta 22'şer test geçti. [Denetim](engine/test_ue_inputs.py), [dizin](engine/test_ue_index.py) ve [iki parçanın birlikte çalışması](engine/test_index_scan.py) sentetik girdilerle sınandı. Üç dağıtım dosyasına yakın boyutlarda üretilen üç deneme girdisindeki toplam 27.398 satır üç tekrarda doğru sayıldı. Bu satır sayısı deneyde belirlendi. Gerçek Cronos kayıtlarının dosya biçimi ve satır sayısı bilinmiyor.

## 4. Birleştirmeden önce

1. Önce aynı sürümün yerel AMD kaydı ve shader arşivlerinin erişilebilirliği doğrulanmalı. Girdi desteklenen biçimdeyse kapsanan durumlar ve eksik programlar sayılmalı. Önceden hazırlanmış durumların ilk kullanımda tüketilip tüketilmediği ayrıca izlenmeli.
2. Fiziksel GPU'da ilk karşılaşma ile tekrarları, PSO oluşturma ve beklemeyi, bellek ayırma ve veri aktarımını ayrı zaman çizelgelerinde eşleştirmek gerekiyor. Bir fonksiyonun uzun kareyle çakışması tek başına neden olduğunu kanıtlamıyor.
3. Oyunun kendi önbelleği zaten aynı işi yapıyorsa ikinci önbellek eklemeyelim. [Epic'in bellek uyarısı](https://dev.epicgames.com/documentation/en-us/unreal-engine/pso-precaching-for-unreal-engine?application_version=5.5) nedeniyle tüm PSO'ları bellekte tutacak ayar açılmadı. Bu deneyden oyun için sabit bir havuz boyutu çıkarılmadı.

[İlk deneyin kaynakları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/56c1993be4a114dafb46c81a512bc788652f44a1), [ikinci deneyin kaynakları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/0c1f3058db93c4462844a418e66bc5bd48ecb592) ve [bağımsız iş akışı](../.github/workflows/asd-engine.yml) araştırma dalında. Bu iş akışı yalnız araştırma kaynaklarını alıyor. Oyun, ürün, kurucu, INI, yayın, gecikme ve kare üretimi ayarlarında değişiklik yapılmadı.
