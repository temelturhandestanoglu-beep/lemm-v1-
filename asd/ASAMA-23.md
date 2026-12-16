# 23. aşama · Microsoft’un DX12 örneğini açmadan grafik durumlarını hazırlama

16 Aralık 2026 · [Windows doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49740065738/job/153226362675) · [Test edilen kod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/241cf897d5029358e7499713c1d316a8c1752718/asd) · [Komut, çıktı ve SHA-256 kayıtları](kanit/49740065738-Z.txt) · [Ana rapor](RAPOR.md)

**Üç AMD hedefinin her birinde 11 grafik durumunun tamamını önceden derleyebildik.** Microsoft’un açık kaynaklı [D3D12PipelineStateCache örneğinin](https://learn.microsoft.com/en-us/samples/microsoft/directx-graphics-samples/d3d12-pipeline-state-cache-sample-win32/) özgün shader’larını kullandık. Uygulamanın kendisini başlatmadık. Kök imzası ve sabit grafik ayarları kaynak kodundan biliniyordu. Bu koşul sonucu belirledi.

Aynı 13 shader, aynı kök imzası ve aynı eşlerle yalnızca renk hedefini değiştirince derleyici 11 adayı yine kabul etti. Referansla eşleşme **0/11** oldu. Başarılı derleme tek başına önbelleğin işe yarayacağını göstermiyor.

## Seçici hangi bilgileri kullandı?

| Bilgi | Kaynak |
|---|---|
| İki vertex ve 11 pixel shader’ın aşamaları, giriş ve çıkış imzaları | Windows SDK DXC ile üretilen SM 6.0 DXIL. [Seçici](z_select.py) yalnızca sırasız bayt dizilerini alır. |
| Olası eşler | 2 × 11 olasılığı semantik, indeks, register ve kullanılan bileşenlere göre denedik. 11 eş kaldı. Dosya adları ve efekt sırası bu işleme girmedi. |
| Girdi düzeni | İmzadan iki bilinen düzen arasında seçim yapıldı. Slot, ofset ve veri biçimleri [örneğin başlığından](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/Samples/Desktop/D3D12PipelineStateCache/src/PSOLibrary.h) alınan şablonlardır. |
| Kök imzası | [Örneğin kaynak kodundan](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/Samples/Desktop/D3D12PipelineStateCache/src/D3D12PipelineStateCache.cpp) ve [parametre sırasından](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/Samples/Desktop/D3D12PipelineStateCache/src/D3D12PipelineStateCache.h) uyarlanan sürüm 1.1. İki sabit tampon, bir SRV tablosu ve bir statik örnekleyici. 212 baytlık imza cihaz oluşturmadan serileştirildi. |
| Diğer durumlar | [PSOLibrary.cpp](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/Samples/Desktop/D3D12PipelineStateCache/src/PSOLibrary.cpp) içinde verilen tek renk hedefi, üçgen topolojisi, 1× örnekleme, varsayılan raster ve karıştırma ayarları, kapalı derinlik ve stencil. |
| Referans eşleri | Adaylar derlendikten ve özetleri alındıktan sonra [başlıktaki](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/Samples/Desktop/D3D12PipelineStateCache/src/PSOLibrary.h) tablodan okundu. İlk iki durum açılış için, dokuz durum efektler için. |
| Kimlik | Laboratuvar kimliği `lab.exe / LemmylevniASD / Lab`. Microsoft uygulamasının gerçek kimliği denenmedi. |

[Deney kodu](phase23.py) Python’da iki ayrı aday kümesi hazırladı. Her birini B/G kayıtları üzerinden C++ okuyucusuna, oradan `StorePipelineStateDesc` ile SODB’ye ve AMD derleyicisine verdi. Her kümede 11 kayıt tekrar okunup WARP üzerinde oluşturuldu. Ters ve döndürülmüş girdi sıraları sonucu değiştirmedi. 13 olumsuz kontrol geçti.

Ardından [ayrı bir C++ programı](z_ref.cpp) örnekteki çağrıları WARP üzerinde yeniden kurdu. Bu program seçicinin ürettiği B/G kayıtlarını okumaz. İki taraf aynı kök imzası tarifini kullanır. Kaynak kodu geliştirme sırasında gördüğümüz için bu, önceden bilinmeyen bir uygulamada kör tahmin deneyi değildir.

Referansın 13 kaydının ikisi boş WARP başlatmasında da oluştu. Bu iki anahtarı karşılaştırmadan çıkardık. Her aday için önce ham tanımı, ardından SODB’de seçili alanları, son olarak aynı AMD hedefindeki anahtarları ve değerlerin SHA-256 özetlerini karşılaştırdık. Tam SODB veya PSDB dosyalarının bayt bayt eşit olması gerekmiyor.

## Ölçülen sonuçlar

| Aday | Ham tanım | SODB alanları | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|---:|
| Örnekteki RGBA8 UNORM | 11/11 | 11/11 | 11/11 | 11/11 | 11/11 |
| RGBA16 FLOAT kontrolü | 0/11 | 0/11 | 0/11 | 0/11 | 0/11 |

AMD sütunları derlenmiş anahtarların kesişimidir. Hedef başına 22 değerden doğru profilde 22’si eşleşti. Değiştirilmiş profilde hiçbiri eşleşmedi. Renk hedefi kaynak kodundan biliniyordu. İkinci profil, yanlış ama geçerli bir seçimin maliyetini görmek için kasıtlı olarak üretildi.

| Veri | SODB bayt | RDNA 4 bayt / sn | RDNA 3 bayt / sn | RDNA 2 bayt / sn |
|---|---:|---:|---:|---:|
| Kaynaktaki 11 durum | 495.616 | 151.552 / 0,1166 | 151.552 / 0,1223 | 167.936 / 0,1439 |
| Değiştirilmiş 11 durum | 495.616 | 147.456 / 0,1205 | 159.744 / 0,1211 | 172.032 / 0,1256 |
| WARP kaydı, iki ek durumla | 495.616 | 159.744 / 0,1209 | 176.128 / 0,1269 | 180.224 / 0,1316 |

Süreler bağımsız derleyici işlemlerinin tek çalışmadaki duvar saati ölçümüdür. Ek araçlar, kurulum, oyun içi süre ve fiziksel GPU performansı bu sayılara dahil değil. Altı aday derlemesi ve üç referans derlemesinde reddedilen PSO sayısı sıfırdı.

### Tekrar kontrolü

[İkinci Windows işinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49740742186/job/153228555322) aynı işlemler tekrarlandı. [İkinci işin kaydı](kanit/49740742186-Z.txt) kaynak ve üretilen shader özetlerini de içeriyor. Yukarıdaki süreler ve boyutlar ilk örnek işine ait.

- 19 kaynak dosyasının, 13 DXIL programının, kök imzasının ve boş kontrol dahil dört SODB’nin SHA-256 özetleri iki çalışmada aynıydı.
- Üç hedefteki 12 PSDB dosyasının tamamının dosya özeti iki çalışma arasında değişti. Örneğin RDNA 4 için doğru profil ilkinde 151.552, ikincisinde 147.456 bayttı. Dosya düzeninin neden değiştiği bilinmiyor.
- Her çalışmanın kendi WARP karşılaştırmasında aynı 11/11 ve 0/11 sonuçları elde edildi. İki farklı çalışmanın tüm AMD değerleri birbirleriyle karşılaştırılmadı. Bir PSDB dosyasının bütünlüğünü denetlemek için o dosyanın üretildiği anda alınan özet geçerlidir. İkinci bir derlemenin aynı dosya özetini vereceğini varsaymıyoruz.

İlk çalışmanın bu örnek için ayrılan işi başarılıydı. Aynı çalışmanın diğer işinde, önceki EXE özetiyle uyuşmayan bir MSVC derlemesi reddedildi. [Derleme kontrolünün ayrıntıları](ASAMA-22.md#derleyici-değiştiğinde) ana deneyle birlikte kaydedildi.

## Ortam ve tekrar üretim

[Dal iş akışında](../.github/workflows/asd.yml) ayrı bir `sample` işi çalıştı. Windows Server 2025, yapı 26100, Intel Xeon Platinum 8573C, Microsoft Hyper-V Video, Microsoft Basic Render Driver ve Windows SDK DXC 10.0.26100.0 kullanıldı. `list --adapters` donanım için etkin derleyici bildirmedi. AMD eklentileri yoldan açıkça seçildi.

1. `python -u "$env:GITHUB_WORKSPACE\asd\packages.py"` ile Agility SDK 1.621.0 ve AMD 32.0.32029.2010 ile 32.0.21045.29003 paketleri geçici dizine alındı. [A0 lisansları ve özetleri](RAPOR.md) geçerli. RDNA 4 ve 3 için ABI `9007201353795546`, RDNA 2 için `9007200633975115` kullanıldı.
2. `call asd\build.cmd p4` ve `call asd\build.cmd z-ref` ayrı dizinlere derlendi. MSVC, eski akış yapısındaki hizalama için C4324 uyarısı verdi. Her iki derleme de geçti.
3. `python -u "$env:GITHUB_WORKSPACE\asd\phase23.py"` ile [sabitlenmiş 19 dosya](z_source.py) doğrulandı. Kaynak sürümü [f07dd946](https://github.com/microsoft/DirectX-Graphics-Samples/tree/f07dd946f12850a735847a3eff51e1245a2327aa/Samples/Desktop/D3D12PipelineStateCache). Microsoft’un MIT lisansı ve bildirimi [NOTICE](NOTICE) içinde. Dış kaynaklardan yalnız HLSL derlendi. Proje dosyasından Release x64 için giriş noktası, aşama ve shader modeli okundu. Microsoft’un MSBuild projesi veya C++ programı çalıştırılmadı. Farklı DXC sürümlerinin aynı baytları üreteceği varsayılmadı.
4. `d3dconfig` ile geçici WARP toplama ayarı temizlendi. Son uygulama listesi boştu. Z aşamasında D3DSCR kaydı yok. Bu işten ikili dosya veya shader yayımlanmadı.

## Lemmylevni için karar

Bu deneyde işimize yarayan ek bilgi, ilgili uygulamanın sürümüne ve görüntü ayarlarına ait grafik tarifiydi. Aynı shader’larla iki geçerli ama birbirinin yerini tutmayan sonuç ürettik. [22. aşamadaki](ASAMA-22.md) harita ve geçmiş sürüm sınırları da bu nedenle önemli.

İlk açılış öncesinde bilinen bir uygulama için doğrulanmış bir grafik listesi veya kaynak profilinin bulunması umut verici. Profil bilinmiyorsa yalnız DX12 ve yerleşik yükseltici tespitiyle kullanıcıya düzeltmenin etkin olduğunu bildirmemeliyiz. [Epic’in ASD aracında](https://dev.epicgames.com/documentation/unreal-engine/generating-a-state-object-database-for-advanced-shader-delivery) grafik PSO’ları için önbellek gerekiyor. Ticari oyun dosyalarının erişilebilirliği ve kapsamı, gerçek sürücü isabeti, FPS, kare süreleri, takılma etkisi ve ürün uyumluluğu bilinmiyor. Yeni bir kullanıcı testi gerektiren işlem yapılmadı.
