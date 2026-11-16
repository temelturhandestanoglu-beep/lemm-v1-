# Lemmylevni 1.6.4 — Daniel DLSS MFG üçüncü sağlayıcı tasarımı

## Durum ve kaynak tabanı

Bu belge tasarımı ve değişen kanıtı birlikte kaydeder. Daniel artık OptiScaler içindeki ayrı enum/provider, model doğrulama, özel bootstrap, tek menü ve ayrı tanılama yollarına bağlanmaktadır. Çalışma **D1-preview** olarak sınıflanır; gerçek Windows/D3D12/oyun kabulü veya bütün API yollarının tamamlandığı anlamına gelmez. Gerçek pre3 host ve onunla eşleşen stub, 80 baytlık HostStart ABI 1 sözleşmesini birlikte doğrulamıştır. İlk public-Init-only yaklaşımı bu yeni kanıtla değiştirilmiştir.

İncelenen kaynak: `922eb4195c428b0f03b4619c218d3761c8278647`, ağaç `0efec32ad5f2e3f15a671c62118c3ceb3bef0d17`. Çalışma dalı `feature/daniel-dlss-mfg-164`. Çalışma kökü `/workspace/scratch/ae8cdd7acb1d/work-diagnostic`; aşağıdaki kaynak yolları bu köke göredir.

Bu taban R4 F5 kurtarma davranışını taşır. Önceki altı derleme ve 35 regresyon grubu yalnız o tabana aittir. Daniel değişiklikleri yeni son temiz commit'ten yeniden derlenir ve genişletilmiş regresyon kapılarını ayrıca geçer. CPU simülasyonu, Windows hedefiyle derleme ve gerçek oyun çalıştırması ayrı kanıt sınıflarıdır.

Önceki Daniel'siz 1.6.4 adayının kurucu matrisi kullanıcı kapsamı genişlettiğinde exit 130 ile durdu; o koşu 36/36 sayılmaz. Güncel kaynak, derleme ve paket sonuçları teslim kanıtında ayrıca kaydedilir. Gerçek Windows/GPU erişimi bulunmadığından kararlı sürüm kabulü açık kalır.

## 1. Kullanıcının kararları

Mustafa'nın bu çalışma için açık talepleri şunlardır:

- Daniel'ın yalnız **DLSS MFG** tarafı eklenecek. Mochizuki NR korunacak; Daniel NR'ye geçiş yapılmayacak.
- Motor OptiScaler/Lemmylevni içinde üçüncü seçenek olacak. Görünen sıra **XeMFG → ANR → Daniel DLSS MFG** olacak.
- Hedef sürüm 1.6.4. Mevcut çalışan mod bozulmayacak.
- Hedef kapsam eski ve yeni, yükselticili ve yükselticisiz oyunlar. İnceleme yalnız doğal DX12 oyunlarla bitirilmeyecek; mevcut legacy F5 ve API taşıma yolları da değerlendirilecek.
- Ayrı NeuralHub uygulaması veya menüsü çalıştırılmayacak. Daniel yalnız OptiScaler menüsünden yönetilecek; mevcut runtime/model dosyaları doğrudan kullanılacak.
- Mochi NR, F5, HUD, gecikme denetimi, çarpanlar, pencere/resize, ayar kaydı ve tanılama ile birlikte çalışma kapsam içindedir. Bir kare için tek FG motoru ve tek sunum sahibi korunur.
- Kullanıcı iki somut düzeni ayrıca istedi: **Input OptiScaler → Output Daniel** ve **Input FSR FG → Output Daniel**. Native ortak FSR FG ve FSR 3.0 kimliği Daniel seçiminde korunur. FSR FG girişi sunmayan eski oyun, mevcut OptiScaler/F5 taşımasını kullanır; olmayan native giriş varmış gibi gösterilmez.

Kullanıcının önceki gözlemleri ayrı tarihsel kanıttır: hareket kenarlarını koruma ayarını kapatınca akıcılık/FPS iyileşmiş; CoD2'de Interleaved yerine Fast Passes seçince sorun toparlanmıştır. Bunlar yeni Daniel yolunun performans sonucu değildir. Eski Daniel NR denemesinin neden 9 FPS verdiğini bilmiyorum.

"Her oyunda çalışsın" kapsam hedefidir. Her oyunda çalıştığı veya kesin bir FPS kazancı sağladığı yönünde peşin bir garantiye dönüştürülmez. Her API ve giriş yolu için uygulanan, sınanan ve henüz doğrulanmayan durumlar ayrı kaydedilir.

## 2. Doğrulanan kanıt ve açık sorular

### Kullanıcının gönderdiği paket

Girdi: `/workspace/scratch/ae8cdd7acb1d/upload/NeuralHub_v0.9.0-pre3.zip`.

- ZIP boyutu: 27.427.812 bayt.
- ZIP SHA-256: `57de085012c402defb5b24115a709121011b0a8eeacaa993715837617819583c`.
- ZIP'in tek üyesi: `NeuralHub_v0.9.0-pre3_setup.exe`, 27.435.798 bayt.
- Standart PE sürüm bilgisi 0.9.0-pre3'ü doğruluyor. Kurucu NSIS 3.11; dış kurucunun PE32/x86 olması FG çalışma zamanının mimarisini göstermez.
- Ayrı salt okunur incelemede standart NSIS çıkarma sonucunda x64 `neuralhub.exe` ve kurucu eklentileri bulundu. Yöneticinin SHA-256 değeri `6e8132903f46506bf009681bdbbddb4c7bedfe792e9b4ecfe790bacb8f049fef`; `neuralhub.exe` için PE export directory yok. Ürün veya kurucu çalıştırılmadı; disassembly/decompilation yapılmadı.
- Yöneticinin içindeki standart arşiv girişinden 96.768 baytlık x64 `neuralhub_stub.dll` bulundu; SHA-256 `530a782626d82c1015b5eb76faefe08c182b1f5daf5ea4cb66c9365cda7f88e2`. Export tablosunda `NeuralHubStub_Abi` var; mevcut Custom FG yolunun beklediği NGX D3D12 girişleri bulunmadı. Bu stub, gerçek FG inference/host DLL'i olarak kabul edilmez.
- Yönetici içinde düz veri olarak bulunan ve kök ajan tarafından JSON olarak ayrıştırılan ayar şeması, FG için 2x–6x seçeneklerini, Game/Fixed/Dynamic modlarını, `[FrameGeneration] Provider=DLSS-FG`, `[Enhancement] Provider=Off` ve `[RayReconstruction] Provider=Passthrough` ayrımını gösteriyor. Şema `neuralhub.exe` içinde 5.314.840 bayt konumundan başlayan 32.776 baytlık veridir. Bunlar ayar yüzeyinin kanıtıdır; bütün çarpanların RX 9070 XT'de kabul edildiğinin veya üretildiğinin kanıtı değildir.
- Aynı şemada `[Upscaling] Provider=Passthrough` açıklaması, DLSS isteyen oyuna FSR verileceğini söylüyor. Dolayısıyla adında Passthrough bulunması, SR çağrılarının değişmeden geçtiği anlamına gelmez. Yalnız enhancement'ı kapatan bir INI, Mochi/OptiScaler SR akışının korunacağını kendi başına kanıtlamaz.
- Düz metinde `neuralhub_host.dll`, `NeuralHub_HostAbi`, `NeuralHub_HostVersion`, `NeuralHub_HostStart`; kayıt yolu olarak `Software\\Danielblnc\\NeuralHub` ve `StorePath`, `RuntimePath`, `RuntimeVersion`, `RuntimeAbi` adları görüldü. Bunlar yükleme/keşif için araştırılabilecek adlardır. Fonksiyon prototipi, çağrı kuralı, gerçek DLL export'u veya FG-only kullanım sözleşmesi değildir.

İlk kurucu metinleri HostStart imzasını kanıtlamamıştı. Sonraki exact host ve eşleşen stub incelemesi, tüm 80 bayt alanları ve ABI 1 denetimini bağımsız olarak ortaya koydu. `DanielHostContract.h` bu doğrulanmış yerleşimi kullanır; private RVA çağrısı veya hazır bayrağına yama yapılmaz. Gerçek DLL'in çalıştırılması hâlâ ayrı kabul kapısıdır.

Statik inceleme özeti `/workspace/scratch/ae8cdd7acb1d/neuralhub-static-inspection/inspection-metadata.json` dosyasında; SHA-256 `97d0109b76c8af183e573318980bffa68a334c8b7e099fc03775bea952cef846`. Kaynak şemanın SHA-256 değeri `83e3837762cff710c008008f1a1226ae17c97a63efbda30b39cbdca92b6afdc0`. Aynı dizindeki `nsis-list.txt`, `manager-embedded-list.txt` ve `stub-selected-export-metadata.txt` dosyaları çıkarma/export kanıtını tutar. Bu özet gerçek runtime indirme URL'si veya HostStart çağrı imzası doğrulamamıştır.

Bu dört metin kanıtının aynı baytları `docs/superpowers/evidence/2026-11-16-neuralhub-pre3/` altında kaynak kaydına da eklendi. Üçüncü taraf EXE/DLL dosyaları veya tam ayar şeması bu kayda eklenmedi. Gerçek host DLL'inin edinilmesi incelemeyi ilerletir; tek başına FG-only uyumluluğu, çağrı sözleşmesi veya her oyun desteği kanıtlamaz.

### Mevcut kaynakta bulunan bağlantılar

| Kaynak / sembol | Doğrulanan davranış |
| --- | --- |
| `OptiScaler/framegen/nvngx/Nvngx_Custom.cpp` — `CustomFg::DllPath`, `Names`, `Nvngx_Custom::LoadLibraries` | `custom/<ad>/dlssg` sağlayıcılarını bulur; NGX girişlerini alır. ANR klasör adına bağlı bir üretim kabul koşulu yoktur. |
| `OptiScaler/framegen/nvngx/Nvngx_DllProxy.h` — `isDx12Available`, `isVulkanAvailable` | Init, Shutdown, scratch size, Create, Release ve Evaluate girişlerinin API'ye uygun tam grubunu arar. |
| `OptiScaler/framegen/nvngx/Nvngx_DllProxy.cpp` — `OnInitResult`, `QueryReportedParameters` | Başarılı Init sonrasında `DLSSG.MultiFrameCountMax` sorgular. İstenen çarpan ile sağlayıcının bildirdiği kapasite ayrı kavramlardır. |
| `OptiScaler/framegen/IFGFeature.h`, `IFGFeature_Dx12.h` | Renk/depth/velocity/HUD/UI, frame/reset/camera, kaynak state ve ömürleri, queue ve swapchain sözleşmesi mevcut. |
| `OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp`, `DLSSG_Common.cpp` | Streamline frame token, `SetTagForFrame`, constants, guide askısı ve Present yaşam döngüsünü yürütür. |
| `OptiScaler/with_dx12/dx11_with_dx12_sc.cpp` — `Present`, `HostPresentBoundary` | Host F5/NR kaynaklarını DLSSG veya XeFG tüketicisine verir; geçişte kuyruk boşaltma, retirement ve geri dönüş uygular. |
| `OptiScaler/framegen/HostFgSwitchSettings.h` — `Supported` | Boş olmayan herhangi bir Custom adıyla `Upscaler + DLSSG` seçimini kabul eder. |
| `OptiScaler/dllmain.cpp` | x86 host'un alamadığı doğal oyun NGX girişini Custom sağlayıcılar için `Upscaler + DLSSG` yoluna düzeltir. |

### Sonraki ek: gerçek host ve manifest

- `neuralhub_host.dll`: 12.127.744 bayt, AMD64 PE32+ DLL; SHA-256 `5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b`. Kullanıcının `.nh_payload` kaydındaki boyut ve özetle birebir eşleşir. Manifest bir dosya listesidir; DLL içeriğini barındıran arşiv değildir.
- DLL 907 adlandırılmış export içerir. D3D12 için Init, GetCapabilityParameters, AllocateParameters, DestroyParameters, GetScratchBufferSize, CreateFeature, EvaluateFeature, ReleaseFeature, Shutdown ve sekiz tipin C parametre getter/setter girişleri vardır. Native Vulkan Create/Evaluate/Release grubu yoktur; Vulkan/CUDA/D3D11 Init adları tek başına bu API'lerin desteklendiğini göstermez.
- Metin sürümü `v0.9.0-pre3` olarak bulunmuştur; PE sürüm kaynağı ve sertifika dizini yoktur. Bu bir üretici imza doğrulaması değildir.
- Hostun tanılama metni, yabancı parametre nesnesiyle `PopulateParameters_Impl` çağrısını reddettiğini ve yabancı `DestroyParameters` çağrısını yok saydığını bildirir. Create/Evaluate'ın da yabancı nesneyi reddettiği sonucuna varılmaz.
- OptiScaler'ın mevcut Custom kapasite sorgusu kendi stack parametre nesnesini Populate'a verir. Daniel adapterı bunun yerine hostun GetCapabilityParameters sonucunu hostun C getterlarıyla okur ve aynı hostun DestroyParameters çağrısıyla bırakır. Caller-facing Populate yalnız FG alanlarını yerel virtual Set ile yazar.
- Scratch/Create/Evaluate için ilk aday, mevcut public `NVSDK_NGX_Parameter*` arayüzünü değiştirmeden aktarmaktır. Bu, bilinmeyen key/type'ları tahmin ederek kopyalama riskini önler. Hostun bu arayüzü kabulü Windows çalışma zamanı kontrolüdür; başarısız çağrı farklı bir nesneyle otomatik tekrarlanmaz.
- GetCurrentSettings wrapper handle'ı registry üzerinden native handle'a çözer, Release ile aynı yaşam döngüsü kilidini kullanır. Exact pre3 callback `0x6a080`, ikinci argüman parametre tablosuna unsigned MustCallEval/BurstCaptureRunning yazar; ilk argümanı kullanmaz. Bu değerler üretilmiş/sunulmuş kare sayısı değildir. EstimateVRAM opaque aktarılır ve adapter tarafından çağrılmaz. CPU fake callback testi gerçek DLL yürütümü sayılmaz.
- NVIDIA public core Init şekli kullanılır; oyun Init_Ext'i provider'ın aynı Init yoluna bağlanır. HostStart ayrıca eşleşen stub'un doğrulanmış ABI 1 sözleşmesiyle çağrılır. Sadece export adından prototip türetilmez.
- Ayar şeması Enhancement varsayılanını DLSS-NR, RayReconstruction varsayılanını DLSS-RR olarak tanımlar. Ayarsız yükleme FG-only sayılmaz. Host metinlerindeki stage/addon seçimi, yalnız FG aşamasının seçilebilmesini sınanabilir bir aday yapar; hook izolasyonu kanıtı değildir.
- OptiScaler'ın DisableChecks/ScopedSkipDxgiLoadChecks korumaları yalnız kendi yönlendirmelerini etkiler; Daniel'ın bağımsız hook kurmasını engellemez. Public NGX girişinin kullanılabilmesi ile hook kurulmadan çalışması farklı sorulardır.

Public header kaynakları: <https://github.com/NVIDIA/DLSS/blob/main/include/nvsdk_ngx.h> ve <https://github.com/NVIDIA/DLSS/blob/main/include/nvsdk_ngx_params.h>. İlk inceleme `docs/superpowers/evidence/2026-11-16-neuralhub-host-pre3/`, yeni bootstrap/model/Present kanıtı `docs/superpowers/evidence/2026-11-16-neuralhub-bootstrap/` altındadır.

### Doğrulanmış bootstrap ve kalan sunum koşulu

Host gerçek `neuralhub_host.dll` adıyla yüklenince DllMain bootstrap'ı atlar. HostStart olmadan public Init `0xBAD00002` kapısında kalır. Adapter doğru hash/ABI/sürümü, mevcut Data/index.ini `[fg] File/Sha256` kaydını ve gerçek model karmasını doğrular. Store/settings.ini modun özel dizinindedir; model DataDirectory bağımsızdır. Hostun olası Data/cache yazımı tamamen yazısız çalışma garantisi vermez.

HostStart global NGX yönlendirmeleri kurabildiğinden yalnız INI'deki Passthrough ayarı yeterli değildir. İki GetProcAddress detour'u hazır olmadan host yüklenmez. Doğrulanmış hostun kendi export istekleri özgün girişten geçer; oyun NGX istekleri Opti üzerinden SR/NR sahipliğini korur. Overlay tuşu 255, yalnız exact host çağıranına uygulanan kalıcı dar filtreyle bastırılır.

Host Evaluate caller'ın OutputInterpolated kaynağına hesaplama yazar; mevcut Streamline sunumu korunur. Exact bundled Streamline en çok beş ara kareyi, 1 tabanlı MultiFrameIndex ile yönetir. Hostun compute açılışı doğal ilk Present'e bağlıdır. Ayrı hook iş parçacığı nedeniyle HostStart dönüşü, oyun swapchain–queue eşlemesinin hazır olduğunu kanıtlamaz. Özellikle swapchain erken oluşursa bu eşleşme gerçek Windows'ta gösterilmelidir; simülasyon bu açık koşulu kapatmaz.

## 3. Yaklaşımlar ve mühendislik önerisi

Bu bölümdeki mimari seçimler mühendislik önerisidir; kullanıcının bir DLL ABI'sini veya teknik uygulama yolunu seçtiği iddia edilmez.

| Yaklaşım | Koşul ve kazanç | Sınır / karar |
| --- | --- | --- |
| Mevcut DLSSG/Streamline sunum yolu ve ayrı Daniel NGX adapterı | Host public NGX core sözleşmesini kabul ederse ortak kaynak/sunum altyapısı kullanılabilir. | Öncelikli aday. Genel Custom loader kullanılmaz; açık host yolu, ayrı kapasite sorgusu ve seçili sağlayıcıya özel yükleme gerekir. |
| Belgelenmiş farklı FG API'sine yeni adapter | Daniel ayrı bir FG API'si sunarsa Lemmylevni'nin mevcut kaynak ve presenter sınırına adapter yazılabilir. | Header/prototip, queue/fence, kaynak ömrü, init/shutdown ve FG-only sözleşmesi olmadan başlanmaz. |
| NeuralHub'ın harici FG sahibi olduğu mod | Mevcut `[FrameGen] External=true` yolu OptiFG'yi kapatıp NR/SR'yi açık bırakabilir; birlikte çalışma araştırmasında yararlı olabilir. | Kullanıcının OptiScaler içinde üçüncü motor talebini tek başına karşılamaz. Bu seçenek entegrasyon teslimi gibi sunulmaz. |

Uygulanan seçim `FGNvngxReplacement::Daniel=6` olur; önceki enum değerleri korunur. Ayrı provider mevcut DLSSG sunumundan sürülür; genel Custom loader Daniel hostunu açmaz. Daniel'a geçiş veya ondan ayrılış yeniden başlatma gerektirir. Daniel NR açılmaz.

## 4. Korunacak davranışlar

- R4 F5 hareket onarımı, safety/continuity, reset politikası ve shader baytları.
- Mochi NR ağ/model seçimi, ağırlık doğrulaması, geçiş sayısı, Fast/Interleaved seçimi ve mevcut kullanıcı ayarları.
- XeFG'nin mevcut çağrı, pacing, kapasite ve fallback davranışı.
- ANR B18 çalışma dosyaları, ayar dosyaları ve mevcut davranışı. `packaging/v164/anr-b18.json` kilidi esas alınır; Daniel dosyaları ANR klasörüne yazılmaz.
- Tek etkin FG/presenter sahibi; geçişte önceki GPU kaynaklarının güvenli emekliliği.
- Kurulum/yükseltme/geri alma/kaldırma sırasında kullanıcı ayarları ve kullanıcıya ait model/runtime dosyaları.

Daniel'ın çalışması için eski motorların kontrolleri, source/SDK kimliği veya fence beklemeleri kaldırılmaz. Yeni sağlayıcıdaki hata mevcut motorun adıyla başarıya çevrilmez.

## 5. Sağlayıcı seçimi ve başlatma

### Ürün yüzeyi

Kare üretimi alanında sabit sıra XeMFG, ANR, Daniel DLSS MFG olur. Daniel'ın durumu bulunamadı, uyumsuz sürüm/API, yeniden başlatma gerekli, başlatma hatası veya etkin olarak gösterilebilir. Yalnız kurucu/yönetici bulunduğunda "hazır" yazılmaz.

`CustomFg::Names` şu anda dosya sistemi sırasına dayanır; üçüncü seçenek sırası buna bırakılmaz. Mevcut `engineName` bütün Custom sağlayıcılara ANR diyor; yeni motorun görünen ve kaydedilen kimliği ayrı olmalıdır. İstenen seçim, kabul edilen seçim ve gerçekten etkin sağlayıcı ayrılır.

### Admission ve yanlış fallback'i önleme

`Nvngx_FG::isCustomAvailable` bugün bütün Custom sağlayıcıların API bulunabilirliğini birleştirir. ANR'nin hazır olması Daniel'ın hazır olduğunu göstermez. Yeni seçim, seçili Daniel dosyasının mimari/sürüm/ABI ve bağımlılıkları üzerinden değerlendirilir.

`dllmain.cpp`, eksik Custom klasöründe replacement'ı sıfırlar; `Nvngx_FG::getProvider` kullanılamayan sağlayıcıdan Arturs/FFX/Nukems'e düşebilir. Bu eski politika, yeni Daniel seçiminin yanlış başarı üretmesine yol açmamalıdır. Daniel için beklenen provider kimliği doğrulanamıyorsa Daniel etkin sayılmaz. Hata durumunda önceki etkin motorun korunması veya ona açıkça bildirilen geri dönüş, Daniel başarı sayacını ilerletmez. Eski sağlayıcıların davranışı gereksiz yere topluca değiştirilmez.

Çarpan seçenekleri gerçek init/capability kabulüne göre sınırlanır. Şemada 6x bulunması veya menüden 4x seçilmesi, o kadar kare üretildiği anlamına gelmez.

### Yalnız FG

Daniel enhancement/NR yolu kapalı kalır. `[Enhancement] Provider=Off` mevcut yönetici şemasında görülmüştür; aynı ayrımın gerçek runtime tarafından nasıl uygulanacağı sözleşmeyle doğrulanmalıdır. Mochi NR kapalıyken de Daniel FG çalışabilmelidir; Mochi açıldığında iki NR ardışık uygulanmamalıdır.

SR/RR sahipliği de ayrıca korunur. Şemadaki Upscaling Passthrough seçeneği DLSS isteklerini FSR'ye çevirebildiğinden, yalnız FG ayarını açıp diğer sağlayıcılara Passthrough yazmak yeterli değildir. Gerçek DLL girişleri/hook sözleşmesi Daniel'ın yalnız FG tükettiğini, mevcut DLSS/FSR/XeSS seçimini veya RR akışını sahiplenmediğini gösterebilmelidir. FG-only ayrıştırma mümkün değilse bu, kullanıcının yalnız MFG isteği açısından engeldir; model/yükseltici değişikliği gizlenerek entegrasyon tamamlandı sayılmaz.

## 6. Kaynak ve sunum yaşam döngüsü

Ortak teslim birimi bir kaynak kare kimliğine bağlı renk, hareket, depth, varsa HUD/UI, kamera/reset ve kaynak state bilgileridir. Daniel'a teslim edilen bütün bileşenlerin aynı kare/generation'a ait olduğu, doğru adapter/device üzerinde bulunduğu ve tüketici bitene kadar yaşadığı doğrulanır.

NR etkinse FG'nin okuyacağı renk, Mochi'nin tamamladığı doğru kare olmalıdır. Kuyruk sırası/fence bağımlılıkları korunur. CPU bekleme süresi GPU inference süresi olarak adlandırılmaz. Frame pacing'i aynı anda iki sağlayıcı üstlenmez.

`Dx11wDx12SC::HostPresentBoundary` içindeki `initializedAnr` adı yanıltıcıdır; gerçek davranış ilk başlatılan Custom sağlayıcının adını korumaktır. `StreamlineProxy::InitWithD3D12` süreç içi tekrar başlatmayı da sınırlar. ANR'den Daniel'a geçişte bu korumayı kaldırmak yerine, gerçek runtime güvenli yeniden başlatma/retirement sunana kadar oyun/host yeniden başlatması istenir. Mevcut XeFG–ANR geçişinin çalışan davranışı korunur.

## 7. API ve oyun girdisi matrisi

Bu tablo hedef kapsamı ve mevcut kod durumunu gösterir; Daniel için geçmiş test sonucu değildir.

| Yol | Mevcut bağlantı | Daniel çalışması için açık iş |
| --- | --- | --- |
| Doğal DX12, oyun DLSS-FG girdileri | NGX/Streamline FG girişi ve genel Custom çıkışı var. | Gerçek Daniel çağrı sözleşmesi, loader ve kaynak uyumu. |
| Doğal DX12, DLSS/FSR/XeSS yükselticisi | OptiFG kaynakları DLSSG çıkışına verilebilir. | Kaynak ölçeği, motion/jitter/depth, doğru kare ve FG-only kabulü. |
| Doğal DX12, FSR 3.0 / 3.1 / 4 FG girdileri | Ortak ve legacy FSR giriş adapter'ları var. | Aynı verinin Daniel tüketicisinde doğru kabulü. |
| Doğal DX12, yükselticisiz F5 | `FinalImageFrameGen` DLSSG'yi destekliyor. | F5 kaynakları, NR sırası ve sunum gözlemi. |
| DX9 x64 | `dx9_with_dx12.cpp` genel DLSSG presenter'ını kabul ediyor. | Kaynak kopyası, gerçek/sentetik depth ayrımı, reset/resize. |
| DX11 x64 | DX11–DX12 wrapper genel DLSSG yolunu destekliyor. | Interop sıra/fence ve hosttan bağımsız yaşam döngüsü. |
| DX9/DX10/DX11/OpenGL x86 | x64 host'a taşınan görüntü DX11–DX12 yolundan geçiyor. | Her proxy/taşıma türünde frame/depth kimliği ve gerçek Daniel çıktısı. |
| OpenGL x64, yükselticisiz | `FgChildPresenter.h` doğrudan XeFG SDK, XeLL ve child swapchain kullanıyor. | Ayrı CustomDLSSG child presenter veya kanıtlı Daniel presenter bağlantısı gerekir. |
| Vulkan x64, yükselticisiz | `VulkanPresentExperimental.cpp::FgPresenter` XeFG/DX12 child sunumuna bağlı. | Mevcut Vulkan–DX12 tesliminden sonra ayrı DLSSG presenter; semaphore/fence ömrü. |
| Native Vulkan FG | `DLSSG_Vk` yolu var. | Daniel'ın gerçek Vulkan sözleşmesi; yalnız DX12 export yeterli değil. |
| D3D10 x64 | `Bridge10` ile D3D11 tarafında NR/menü işlenip oyuna geri kopyalanıyor. D3D11 FG wrapper'ı D3D10'u özellikle dışlıyor. | Görünür FG presenter'ına ayrı bağlantı gerekir; x86 D3D10 host desteği bunun kanıtı değildir. |

OpenGL/Vulkan final-image yollarındaki `wantFg` koşulları yalnız XeFG kabul eder. Menünün API engelini kaldırmak bu yolları uygulamaz. Mevcut XeFG child presenter'ını geniş çapta değiştirmek yerine yeni sağlayıcı için ayrı ve sınırları belirli bir presenter tercih edilir; ortaklaştırma yalnız somut yaşam döngüsü ihtiyacı ölçüsünde yapılır.

Legacy kılavuzlar doğal oyun girdileriyle eşdeğer sayılmaz. `PresentExperimental.h::PrepareGuides`, gerçek depth yoksa depth dokusunu 0.5 ile doldurur ve `lastDepthReal` alanını ayrı tutar. F5'e sentetik depth geçirilmez. Bridge'in varsayılan kamera/zero-jitter verileri de gerçek oyun kamerası olarak etiketlenmez.

## 8. Tanılama ve başarı tanımı

`FrameDropTrace::Provider::Daniel=3` ve ayrı Daniel oturum/JSON alanları eklenmiştir. ANR sayaçları Daniel ile artırılmaz. Mevcut Streamline FPS gözlemi ayrı Daniel kovasında tutulur; Evaluate veya generated/presented sayısı için açık kanıt yoksa alan bilinmiyor kalır. İstenen ve etkin motor ayrı raporlanır.

Kayıt asgari olarak şunları ayırır:

- İstenen sağlayıcı, etkin sağlayıcı, yüklenen dosya/sürüm/ABI kimliği ve başlatma sonucu.
- Kaynak/render FPS'i, SDK'nin bildirdiği sunum bilgisi ve varsa bağımsız OS sunum gözlemi.
- İstenen çarpan, kabul edilen kapasite/çarpan, gerçekten gözlenen sunum grupları.
- NR etkinliği, aynı kaynak kare/generation, F5/gerçek depth durumu, reset/hata/uyarı.
- CPU bekleme ve kayıt süreleri; yalnız gerçek GPU zaman damgası varsa GPU süreleri.

Paketin yüklenmesi, menünün açılması, SDK Init başarısı, çarpan kabulü ve ara karelerin görünür sunumu ayrı kabul basamaklarıdır. Bunlar birbirinin yerine geçmez. Daniel metrik sağlamıyorsa sonuç bilinmiyor kalır; ANR/XeFG sayacı kopyalanarak Daniel başarısı üretilmez. Ana FPS artsa bile kaynak FPS düşüşü ve pacing dağılımı ayrı değerlendirilir.

## 9. Dağıtım ve kullanıcı dosyaları

Daniel'ın yayımlanmış lisansının başka paket/launcher içine gömme ve yeniden dağıtım kısıtları mevcut araştırmada görülmüştür: <https://github.com/danielblnc/DLSS-NR-on-AMD/blob/master/LICENSE>. Yeni runtime'ın izinleri ve bağımlılıklarının lisansları gerçek dosyalarla birlikte kontrol edilir. Bir önceki sürüme verilmiş izin, 0.9pre3'e otomatik uygulanmaz.

Ayrı yeniden dağıtım izni doğrulanmadıkça teslim modeli **bizim adapter/algılama kodumuz + kullanıcının resmî NeuralHub/runtime kurulumundan yerel içe aktarma veya dosyalara başvurma** olur. Daniel ve NVIDIA ikilileri/model ağırlıkları Lemmylevni ana ZIP'ine eklenmez. Kullanıcıya ait dosyaların konumu, bütünlüğü ve sürümü kaydedilir; başka sürümler üzerine yazılmaz. Kullanıcının tüm NeuralHub ayarları alınmaz; yalnız gerekli ve belgelenmiş FG konfigürasyonu ele alınır.

İçe aktarma yolu da bilinmeyen ABI'yi çözmez. Manager'ın registry anahtarı veya `RuntimePath` değeri yalnız konum keşfi için kullanılabilir; dosyanın doğru FG runtime'ı olduğuna kanıt değildir. Kimliği doğrulanmayan veya eksik runtime mevcut ANR kurulumunu bozmadan reddedilir.

## 10. Uygulanabilir doğrulama kapıları

### G0 — Runtime kabulü ve FG-only sınırı: kısmen karşılandı, hâlâ açık

Gerçek host dosyası, mimari, hash ve public NGX export grubu elde edildi. Public header üzerinden adapterın CPU sözleşmesi yazılabilir ve test edilebilir. Gerçek init/capability/evaluate/present/shutdown kabulü, model bağımlılığı ve kaynak/fence ömrü ayrıca doğrulanır. FG-only yapılandırmanın Daniel NR'yi kapattığı ve SR/RR çağrılarını yeniden yönlendirmediği gözlenir; Passthrough adı bu doğrulamanın yerine geçmez. Bu kapı geçilmeden yalnız menü seçeneği, CPU fake testi veya Init başarısı tamamlanmış FG entegrasyonu sayılmaz.

### G1 — Seçim ve adapter'ın taşınabilir kontrolleri

Yalnız değişen davranışı sınayan kontroller eklenir. Mevcut üretim gövdelerini kullanan bağlantılar:

- `tests/test_custom_fg_runtime.py`, `custom_fg_runtime.cpp.in`: eksik export, API ayrımı, Init hatası, kapasite, parametre ve handle ömrü.
- `tests/test_anr_routes.py`, `test_bridge_anr_shortcut.py`, `test_fg_menu_policy.py`: üçüncü seçenek sırası/kimliği, config roundtrip, x86 host başlangıcı, eksik Daniel varken mevcut ANR'nin hazır görünmesiyle yanlış kabul oluşmaması.
- `tests/test_host_fg_switch.py`, `host_fg_switch_boundary.cpp.in`: yanlış sağlayıcı, aday hatası, retirement/fence hatası, önceki motora açık geri dönüş ve ANR–Daniel yeniden başlatma sınırı.
- `tests/test_fsr4_anr_input.py`, `test_fsr30_anr_adapter.py`: mevcut FSR kaynak adapter'larının davranışını koruma.
- `tests/test_child_diagnostics.py`: yeni child presenter için Create/Present/Pause/Release, kuyruk/sinyal/resize/arka plan sınırları. Mevcut XeFG testleri korunur.
- `tests/test_game_test_report.py`, `test_bridge_trace_162.py`: Daniel'ı ANR olarak yazmama, fallback'i Daniel başarısı saymama, bilinmeyen gözlemin başarıya dönüşmemesi.

Bu CPU/sahte sınır kontrolleri gerçek DLL/GPU/oyun testi olarak sunulmaz.

### G2 — Gerçek Windows/DX12 başlangıcı

İlk kontrol doğal DX12 ve bilinen gerçek oyun girdileriyle yapılır; amacı çağrı sözleşmesini ve tek presenter sahipliğini doğrulamaktır. Kaynak ve yeni adapter kimliği sabitlenir. Daniel'ın gerçekten yüklendiği, farklı motora düşmediği ve görünür sunuma ulaştığı kaydedilir. Bu aşama diğer API'lerin yerine geçmez.

### G3 — NR/FG maliyetinin ayrılması

Aynı oyun/sahne/çözünürlük/sunum koşulunda dört durum karşılaştırılır: NR kapalı/FG kapalı; NR kapalı/Daniel FG; Mochi NR/FG kapalı; aynı Mochi ayarları/Daniel FG. Fast/Interleaved ve görüntü ayarları karşılaştırma boyunca sabit tutulur. Kaynak FPS, sunum ve frame time dağılımı birlikte değerlendirilir. Gerekli log yoksa eski 9 FPS'nin nedeni hakkında sonuç üretilmez.

### G4 — Hedef API matrisi ve korunmuş motorlar

Tablodaki her uygulanmış taşıma yolu için gerçek pencere/resize/minimize/oyuna dönüş, cihaz veya kaynak yenilenmesi, NR açık/kapalı ve FG kapalı durumu gözlenir. Doğal DLSS/FSR/XeSS girdileri ile F5 yolu ayrı test edilir. XeFG ve ANR'nin önceki çalışır ayarları tekrar doğrulanır. Çalıştırılmayan satırlar başarılı sayılmaz; yalnız native DX12 sonucuyla tüm oyunlar kapsamı tamamlandı denmez.

### G5 — Yeni kaynak kimliğinden teslim

Entegrasyon kabul edilirse son temiz commit'ten gereken altı bileşen yeniden derlenir; tam kaynak snapshot, shader/varlık kimlikleri, gerekli regresyonlar ve gerçek kurucu yaşam döngüsü aynı son kimlikle kaydedilir. ANR B18 baytları ve kullanıcı INI'leri korunur. Eksik/uyumsuz Daniel runtime, yükseltme/geri alma/kaldırma ve kullanıcı dosyalarının sahipliği kurucu matrisine eklenir. Ana paket, kaynak, kanıt, rapor ve SHA-256 dosyaları yeni sonuca göre hazırlanır.

## 11. Engeller ve tamamlanma koşulu

Kullanıcının ürün tercihi açıktır ve gerçek host dosyası artık mevcuttur; yeniden host dosyası istenmez. Açık konular gerçek Windows/x64/DX12 çağrı kabulü, doğru konfigürasyon/stage seçimi, FG-only hook davranışı ve görünür kare sunumudur. Buradaki Wibo çalıştırıcısının x64 PE'yi başlatamaması hostun başarısız olduğu anlamına gelmez. Bu ortam sınırlaması gerçek DLL testi olarak sayılmaz. Private bir arayüz uydurularak kapı aşılmaz.

Tamamlanma, yalnız menüde Daniel adının görünmesiyle gerçekleşmez. Doğru sağlayıcının doğrulanmış sözleşmeyle başlatılması, Mochi NR'den bağımsız FG üretmesi, tek presenter sahipliğiyle görünür sunum yapması, mevcut XeFG/ANR davranışını koruması ve hedef API matrisi için gerçek kapsamın raporlanması gerekir. Performans ve tüm oyun uyumluluğu ölçülmeden yüzde veya kesin düzelme hükmü verilmez.
