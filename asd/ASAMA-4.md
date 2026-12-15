# ASD araştırması · Grafik durumu ve kök imzası

**Evet.** Sentetik v28 verisinden seçilen durumlarla ve ayrıca gömülü kök imzası olmayan shader’larla üç AMD hedefi için PSDB ürettik. Üretilen anahtarlar ile anahtarlara bağlı derlenmiş değerler bağımsız WARP kaydından derlenenlerle eşleşti. Çıktının fiziksel karttaki kullanımını ve bir oyundaki takılma etkisini bilmiyoruz.

15 Aralık 2026 · [Başarılı Windows CI](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49630402903) · [Test edilen kod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/5cb70eb0bcfb7b99b77114c3e8fc0dc84ac0e66c/asd) · [Ortam ve D günlüğü](kanit/49630402903-D.txt) · [E günlüğü](kanit/49630402903-E.txt) · [Ana rapor](RAPOR.md)

## Deney koşulları

GitHub Actions `windows-2025`, görüntü `20261213.340.1`, Windows Server 2025 Datacenter 10.0.26100, AMD EPYC 7763, Hyper-V Video, Microsoft WARP. Python 3.12.10 ve .NET SDK 10.0.405 kullanıldı. Bu çalışmada A0–A5, B ve C deneyleri de geçti. C testinde 128 PSO’nun tamamının önbellek durumu belirsizdi. WARP’ta `ExplicitPsdbsSupported=0` ve AMD dosyası için `CreateShaderCacheSession1=0x80070057` kaydedildi. Fiziksel RX 9070 XT bulunmadığı için donanım adımı atlandı.

[Birinci aşamanın](RAPOR.md) lisans ve bütünlük denetimleri korundu. Microsoft.Direct3D.D3D12 1.621.0 ile AMD.ASDCompilerPlugin 32.0.32029.2010 ve 32.0.21045.29003 paketleri önceki SHA-256 değerleriyle doğrulandı. Tüm paket URL’leri, sürümler ve dosya özetleri D günlüğünde. RDNA 4 için NAVI48, RDNA 3 için NAVI31 ve RDNA 2 için NAVI21 seçildi. Bunlar derleme hedefleri. AMD eklentileri geçici iş dizininde çalıştı.

[NOTICE](NOTICE) kullanılan kaynakların commit, telif ve özet bilgilerini içeriyor. SCSKiller 1.4.10, `70aa79d`, GPL-3.0-or-later. CUE4Parse `cdfa8a2d`, Apache-2.0. Sabitlenen kaynaklar GitHub’dan indirildi. İzole referansları derlemeden önce uzunluk ve SHA-256 kontrolleri yapıldı. CUE4Parse’ın iki kaynak dosyası olduğu gibi kullanıldı. SCSKiller kök imzası deneyinde yalnızca belirtilen metotlar ile Windows seri hâle getiricisi ve ilgili JSON kuralı kullanıldı. SCSKiller kaynak kesitlerine telif, lisans ve kaynak bilgileri eklendi. Çalıştırılabilir dosya, araç, veri tabanı veya shader baytı yayımlanmadı.

## D · Shader çifti dışındaki durumların kurtarılması

[Üçüncü aşamada](ASAMA-3.md) yalnız shader’lardan başlangıç durumunu seçtiğimizde iki sentetik profilde de 32 anahtarın 2’si örtüştü. Bu kez shader’ları ve giriş düzenini yeni baştan ürettik. Kayıtlara renk biçimi, karıştırma, örnekleme ve derinlik bilgisini ekledik. Dört eksen için sekiz shader çiftinde toplam 128 olası birleşim bulunuyor. İki derinlik biçimini ayrıca sayarsak 192 ayrı DirectX tanımı var. Bu deney farklı bir veri seti kullandığından önceki sonuçla hız karşılaştırması yapılamaz.

- [Üretici](ue_fixture.py) gövdelerin sırasını, dizin sırasını ve 32 bit kayıt kimliklerini ayrı ayrı karıştırıyor. Dizinlerin yarısında VS ile PS sırasını kasıtlı olarak ters çeviriyor. Bu bir dayanıklılık kontrolü. Gerçek bir oyunda böyle bir dağılım olduğunu bilmiyoruz.
- [Okuyucu](ue28.py) 49 baytlık başlık, 393 baytlık grafik gövdesi ve 134 baytlık dizin girdisi kullanan sınırlı bir v28 düzenini kabul ediyor. Dört ATTRIBUTE, üçgen listesi, tek renk hedefi, iki renk biçimi, 1× veya 4× MSAA, iki karıştırma ve iki derinlik durumu destekleniyor. Kapsam dışı bir alan tüm girdiyi durduruyor. [Epic’in tanımı](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/RHI/FPipelineCacheFileFormatPSO/GraphicsDescriptor?application_version=5.5) alan adlarını, [EPixelFormat](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/EPixelFormat?application_version=5.5) biçim numaralarını veriyor. Bayt düzenini [CUE4Parse gövde okuyucusuyla](https://github.com/FabianFG/CUE4Parse/blob/cdfa8a2d2cb351331b017f15e0deeca53dc6ea6f/CUE4Parse/UE4/Shaders/PSOPipelineCache/FPipelineCacheFileFormatPSO.cs) sınadık.
- [Çevirici](ue_translate.py) yalnızca oluşturduğumuz önbellek baytlarını, yerel shader sözlüğünü, derinlik seçimini ve aday sınırını alıyor. SHA-1 burada sentetik bir eşleme anahtarı. Unreal’ın gerçek kütüphane hash’ini derlenmiş DXIL üzerinden bu yöntemle elde edebildiğimiz varsayılmıyor. Profilin kimliği, oyun sürümü ve platform alanları sıfır. Gerçek bir Unreal dosyasını okumadık. v28, dosya biçimi numarasıdır. Tek bir motor sürümünü belirlemez.
- Girdideki kök imzası her iki shader’ın içine DXC ile gömüldü. İmzalar eşleştirildikten sonra geçici B/B/B/G kayıtlarına çevrildi, [okuyucuyla](records.h) çözülüp yeniden kodlandı ve `StorePipelineStateDesc` ile yazıldı. [Bağımsız referans](phase4.h) yalnızca bir sahne listesi ve derinlik seçimi alarak WARP üzerinde `CreateGraphicsPipelineState` çağırdı. Aday veritabanları bu referans oluşturulmadan önce derlendi.
- Karşılaştırma aynı SDK, eklenti, aile, ABI ve laboratuvar kimliği içinde yapıldı. Her yakalamadan ayrı ölçülen boş cihaz kümesini karşılaştırmada çıkardık. Veritabanından satır silmedik. Geçici `d3dconfig` ayarlarını her seferinde sıfırlayıp boş uygulama listesini kontrol ettik.

### D1 · Biçim ve hata kontrolleri

İki 32’lik profil aynı sekiz shader çiftini kullanıyor ve her çift için ayrık dörder durum seçiyor. Üçüncü profil 128 olasılıktan sabit rastgele tohumla 48 durum seçiyor. Üç grubun toplamı 112 gözlem. Gruplar arasında tekrar olabilir.

[CUE4Parse deneyi](CueCheck.cs) her gövdeyi özgün okuyucu ve RHI enumlarıyla çözdü. Test için arşiv okuma, sürüm ve hash türlerinin küçük karşılıklarını yazdık. Tam motor veya kütüphane çalıştırılmadı. 112 gövdede 448 alan eşleşti. Üç kısaltılmış gövde reddedildi. [SCSKiller deneyi](StableTest.cs) 112 kayıt kimliğini ve shader kümelerini okudu. Sırası eşleşen 56 girişin düzeni döndü. Dizin sırası bilerek çevrilen diğer 56 kayıt için düzen boş kaldı. Kendi okuyucumuz gövde sırasıyla aşamaları belirleyip iki hash’in de dizinde olmasını şart koşuyor.

601 baytlık tek kayıtlı örneğin tüm kısa önekleri ve geçersiz 4.776 tek bit değişimi reddedildi. Kayıt kimliğinin 32 bitindeki değişiklikler durum bilgisini değiştirmedi. Yinelenen anahtar, çakışan gövde, yanlış aşama, eksik ya da değişmiş shader, farklı kök imzası, bilinmeyen politika, aday sınırı aşımı, yinelenen PSO ve aşırı büyük girdi de reddedildi.

[Yerel sıra kontrolü](kanit/d-siralama.txt) 256 farklı kümede 16.512 giriş için iki ayrı sıralama ve üç aday politikası kullandı. 1.536 geçici grubun içinde toplam 115.552 kayıt karşılaştırıldı. Her iki sıralama da aynı sonuç kümesini verdi. 255 aşım denemesi reddedildi. Bu ek kontrolün shader alanlarında yalnızca kısa yer tutucu baytlar vardı. Windows derleme sayısına dahil edilmedi.

### D2–D5 · Referansla karşılaştırma

Dört grafik ekseni için doğru durum alındığında 32, 32 ve 48 kayıt yeterli oldu. Her profilde başlangıçtaki 128 olasılığın tamamını üretmeye göre sırasıyla %75, %75 ve %62,5 daha az **aday** var. Süre ve takılma için aynı yüzdeler kullanılamaz. Bu sentetik profillerin, referansın isteyeceği tüm kayıtları içerdiği baştan biliniyordu.

| Profil | Referans | Doğru derinlik biçiminde ortak tanım | Diğer biçimde ortak tanım | İki biçimi de ekleyince toplam aday | AMD’de ortak benzersiz anahtar |
|---|---:|---:|---:|---:|---:|
| A | 32 | 32 | 16 | 48 | 32 |
| B | 32 | 32 | 16 | 48 | 32 |
| Rastgele | 48 | 48 | 22 | 74 | 48 |

`PF_DepthStencil` bulunan durumlar için D24_UNORM_S8_UINT ve D32_FLOAT_S8X24_UINT ayrı deney varsayımlarıydı. Stencil testi kapalıydı. Her iki biçimde referans oluşturarak üç seçim politikasını da sınadık. Doğru biçim seçildiğinde 224/224 adet 764 baytlık G tanımı referans programının verdiği tanımla aynıydı. İki derinlik biçimi farklı SODB durumları yarattı. Bu iş yükünde her iki seçenek AMD’de aynı anahtarlara ve aynı değer içeriklerine derlendi. Farklı bir iş yükünde bunun geçerli olup olmadığını bilmiyoruz.

Her hedef için 3 profil × 2 referans × 3 seçim politikası sınandı. Üç hedefte toplam 54 anahtar karşılaştırması ve 54 içerik karşılaştırması yapıldı. Hiçbirinde eksik veya fazla AMD anahtarı ve değeri kalmadı. Yalnızca profil sayısına bakılmadı. Her anahtar, değer türü ve değer içeriğinin SHA-256 özeti karşılaştırıldı. Örneğin rastgele profilde 48 anahtar ve bunlara ait 96 değer eşleşti.

### İlk iki çalışmada neden duruldu?

1. [İlk çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49629084912) A profilinde 32/32 derleme başarısına karşılık 0 ortak ham SODB anahtarı buldu. B aşamasında gözlenen iki kayıt yolunun farkını ilk kabul koşulunda hesaba katmamıştım.
2. [İkinci çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49629757350) 224/224 ham tanımı ve hedef anahtarlarını doğruladı. İçerik kontrolünde boş cihazın tüm değerlerinin her bağımsız derlemede aynı olmasını da şart koşmuştum. Bu varsayım başarısız oldu. Boş cihazın hangi değerinin neden farklı olduğu bilinmiyor.
3. Son koşuda her ikili için ayrı boş cihaz ölçüldü. O cihaza ait iki anahtarın her yakalamada varlığı ve üretilen adaylarda bulunmadığı ayrıca zorunlu tutuldu. İçerik karşılaştırmasından yalnız bu anahtarlara ait değerler çıkarıldı. Her kalan anahtarın iki değeri, ham G tanımları, geri okunan durum alanları ve anahtarlar ayrı ayrı denetlendi. D’de boş cihaz çıkarıldıktan sonra saklanan sütunların değer dağılımında yalnız `Key` ve `RootSignature` farkı kaldı. Aynı giriş imzasının SDK’nın iki yolunda neden farklı saklandığı bilinmiyor. Ham SODB anahtarları sonuç günlüğünde korunuyor.

## E · Shader içinde kök imzası bulunmadığında

Bu deneyde D aşamasındaki kolaylaştırıcı varsayımı kaldırdık. [Yeni HLSL seti](e_shaders.py) kendi içine kök imzası almayan SM 6.0 shader’larından oluşuyor. On altı VS, on altı PS, on altı compute ve iki dışlama örneği var. Her shader’ın DXIL içerdiğini, içinde RTS0 bulunmadığını ve PSV0 tablosunun beklenen etkin kaynaklara karşılık geldiğini denetliyoruz.

1. [Yansıma kodu](e_reflect.h) kurulu Windows SDK’nın `dxcompiler.dll` dosyasını tam yoluyla açıyor. `IDxcContainerReflection` ve `ID3D12ShaderReflection` ile tür, aşama, yazmaç aralığı, kaynak sayısı ve register space okunuyor. Referans sayımlarının dosyası bu adımda silinmiş durumda. Eksikler sıfırla doldurulmuyor.
2. [Bağımsız C++ üreticisi](phase5.h) sınırlı bir profil için kök imzası 1.1 oluşturuyor. PS ve VS için ayrı görünürlük, SRV, sampler ve UAV tabloları, CBV’ler ve altı statik sampler var. Profil ve `meshTier=true` seçimi deneyin girdileri. Shader dosyasından otomatik olarak bulunmuyor.
3. [Referans testi](root_check.py) özgün SCSKiller `BuildStock`, `Quantize`, `UeSamplers` ve `Serialize` bölümlerini geçici olarak derliyor. Girdisi HLSL üreticisinin beklediği kaynak sayıları. Windows seri hâle getiricisi üzerinden `ue-5.5` kuralını kullanıyor. Kuralın sürüm aralığı 5.5–5.7. Kuralın sabit bir bölümünü yeniden üretmek motorun gerçek kullanımını kanıtlamaz.
4. İlk 16 çiftin her birinde dörder durum, ayrıca 16 compute PSO’su var. [Otomatik karşılaştırma](phase5.py) aynı iş akışında hem türetilen imzayı hem farklı mesh erişim bayraklarıyla üretilen bir kontrol imzasını deniyor. Referans programı C# yolundan gelen imzayla gerçek DirectX çağrılarını WARP üzerinde yapıyor. Referans verisi çeviricinin girdisi olmuyor.

Seçtiğimiz profil yalnızca `space0` içinde sıfırdan başlayan, boşluksuz ve tür başına en çok üç yazmaç kullanan belirli shader türlerini kapsıyor. Daha yüksek kapasiteler, bindless, satıcıya özel uzantılar, farklı sampler ayarları ve diğer oyun veya motor bayrakları kapsam dışında. Gizli bir motor bayrağının gerekip gerekmediğini shader yansımasından belirleyebildiğimizi varsaymıyoruz.

### E1–E4 · Sonuçlar

- 48 geçerli shader’ın tamamında kaynak sayımları doğru okundu. Kullanılan yazmaçta boşluk, `space2` kaynağı ve compute olarak verilen pixel shader reddedildi. 32 kök imzası karşılaştırmasının tamamı bayt düzeyinde aynıydı. İmzaların 24’ü benzersizdi.
- WARP’ın aldığı 64 grafik tanımının tümü üretilen G kayıtlarıyla aynıydı. Boş cihaz kayıtları çıkarıldıktan sonra 64 grafik SODB anahtarı da eşleşti. Compute için ham SODB anahtarları 0/16 eşleşti. Bu fark sürüyor.
- Üç AMD hedefinin her birinde **64/64 grafik ve 16/16 compute PSDB anahtarı** ile **128/128 grafik ve 32/32 compute değeri** aynıydı. Her iki kümede 0 ret görüldü. 80 kayıt laboratuvar örneğidir. Oyun içi önbellek isabet oranı bilinmiyor.
- Mesh erişim bayrakları değiştirildiğinde 32 imzanın tamamı değişti. Bu kontrol de aynı AMD çıktılarını verdi. İncelediğimiz shader’lar mesh aşamasını kullanmıyor. Bu yüzden yalnız derleyici çıktısının aynı olmasından yola çıkarak motorun gerçek imzasını bulduğumuzu söyleyemeyiz.

## Dosya boyutu ve gözlenen derleyici süreleri

Aşağıda D’nin 24 bit seçimi ve E’nin türetilmiş imzaları var. Her hedef hücresinde PSDB baytı ve tek derleyici işleminin saniye cinsinden süresi yer alıyor. Girdi sayılarının tamamı kabul edildi. Süreler yalnızca bu CI makinesindeki süreç başlatma ve derlemeyi içeriyor. Shader üretimi, tarama, kurulum ve oyun yükleme süresini ölçmüyor.

| Küme | Girdi | SODB bayt | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|---:|
| D A | 32 | 503.808 | 315.392 / 0,1153 | 335.872 / 0,1231 | 380.928 / 0,1433 |
| D B | 32 | 503.808 | 315.392 / 0,1183 | 335.872 / 0,1214 | 380.928 / 0,1442 |
| D rastgele | 48 | 503.808 | 446.464 / 0,1227 | 475.136 / 0,1269 | 544.768 / 0,1519 |
| E grafik | 64 | 614.400 | 618.496 / 0,1786 | 618.496 / 0,1786 | 757.760 / 0,2274 |
| E compute | 16 | 507.904 | 118.784 / 0,1087 | 118.784 / 0,1009 | 118.784 / 0,0945 |

## Komutlar ve denetim izi

[İş akışı](../.github/workflows/asd.yml) yalnızca araştırma dalında çalışıyor. İlk aşamaların ardından `call asd\build.cmd p4` ve `call asd\build.cmd p5` ile iki ayrı laboratuvar ikilisi derlendi. Geçici dizinde sırasıyla `python -u "$env:GITHUB_WORKSPACE\asd\phase4.py"` ve `python -u "$env:GITHUB_WORKSPACE\asd\phase5.py"` çalıştırıldı. Tüm derleme çağrıları, argümanlar, boyutlar, SHA-256 değerleri, tanılama iletileri ve geri okuma sayımları baştaki D ve E günlüklerinde bulunuyor. Tekrarlanan başarılı kayıt satırları sayıyla özetlendi. Başlıktaki bağlantı tam CI günlüğünü açar.

## Kullanım kararı

**Kurucuya ekleme kararı beklemede.** Hazır ve anlaşılabilen grafik durumu ile güvenilir yerel shader eşlemesi bir araya geldiğinde seçici ön derleme için kullanılabilir veri var. Bu deneyde girdi olarak verdiğimiz grafik kayıtları zaten mevcuttu. Kayıtta bulunmayan bir oyun sahnesinin durumunu bulma ve şifreli, sıkıştırılmış veya sürüme özgü paketlerden veri edinme sorunları bu deneyin dışındadır.

- Deney, tek seferlik hazırlık için gerekli çevrimdışı derlemeyi inceliyor. Windows’taki gerçek kullanıcının cihazında PSDB’nin kabul edilmesi, uygulama kimliği, sürücü güncellemesi ve Lemmylevni ile birlikte çalışma henüz doğrulanmadı.
- Bir sonraki karar için aynı AMD donanım ve sürücüsünde önbellek kapalı ve açıkken aynı sentetik iş yükünün ayrı süreçlerde ölçülmesi gerekir. WARP yalnızca yazılım cihazıdır. Daha sonra gerçek oyunda, aynı rota ve denk soğuk önbellek koşullarında kare süreleri, yüksek yüzdelikler ve uzun kare sayısı karşılaştırılmalı. FPS ortalaması veya tek başına PSDB derlenmesi yeterli kanıt sağlamaz.
- Aynı rotanın kaydını yine o rotada ölçmek kimlik ve kayıt hattını sınar. Dosyadan türetilen bir önbelleğin karşıladığı istekler kapsamı gösterir. Kapsamın oyuncuya faydasına kare süresi dağılımıyla karar verilir.
- RX 9070 XT üzerinde gerçek isabet oranı, oyun içi takılma, FPS ve kare süresi etkisi **bilinmiyor**. Kurulum süresi ve ileriki bir sürücü güncellemesinden sonra ek bekleme gerekip gerekmediği de **bilinmiyor**. Hiçbir ürün özelliği değiştirilmedi. Kurucu, dağıtım, D3DSCR kaydı, oyun testi veya kullanıcı bilgisayarında işlem yapılmadı.
