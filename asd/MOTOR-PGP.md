# Kısmi grafik programları ve AMD sürücü geçişi

16 Aralık 2026 · [Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49852950506) · [Ham ölçümler](kanit/49852950506-pgp.txt) · [Önceki SM 5.0 deneyi](MOTOR-KAYNAK.md) · [Windows deney kodu](pgp/run.py) · [Uyumluluk denetimi](engine/amd_compat.py)

Bu profil için doğrudan DX12 yolunu koruyoruz. Yükleme sırasında işlemci payı varsa yalnızca başlangıçta kullanıldığı bilinen dört tam PSO’yu hazırlamak ve sonraki isteklerde hızlı ön eleme yapmak en iyi sonucu verdi. Bu tercih beklemeyi erken bir aşamaya taşıyor. En düşük toplam süre hâlâ doğrudan oluşturmada. PGP karma yolu toplam sürede hiçbir boyutta üstünlük sağlamadı.

## Neyi karşılaştırdık?

Aynı DirectCraft++ 1.1.5 sürümündeki [HLSL kodunu](https://github.com/duclam2011dz/DirectCraftPP/blob/4f1d9773811a6d8c8444c89c54867cf52fec0f43/shaders/voxel.hlsl) ve yedi benzersiz [grafik durumunu](https://github.com/duclam2011dz/DirectCraftPP/blob/4f1d9773811a6d8c8444c89c54867cf52fec0f43/src/renderer/d3d12_renderer.cpp) kullandık. Özgün yol SM 5.0. Kısmi program deneyinde shader’ları aynı kaynak koddan DXC ile SM 6.0 olarak yeniden derledik. Bu işlem derlenmiş SM 5.0 oyunlarından otomatik dönüşüm sağlamıyor. Windows deneyi oyunu açmıyor. Geometri, doku ve kamera [önceki WARP deneyine](engine/dc_draw.h) ait.

Sürelerini ölçtüğümüz tüm yöntemler **aynı SM 6.0 shader ikililerini** alıyor. Kaynak dosyaları, özgün shader’lar, kök imzası, grafik durumları ve üç DXIL çıktısı için özet doğrulaması var. SM 5.0 ve SM 6.0 karşılaştırması iki farklı WARP sürümünü de kapsıyor.

| Yol | Oluşturma | Çizim |
|---|---|---|
| Klasik | Her tanım için bir PSO | Komut listesi PSO ile açılıyor |
| Tam genel program | Her tanım için iki shader ile tek çalıştırılabilir durum nesnesi | `SetProgram` |
| Karma yöntem (PGP + klasik çizgi) | Paylaşılan bölümler bir koleksiyonda, üçgenler için sonradan bağlama | Üçgenlerde `SetProgram`, çizgide PSO |

İkinci ve üçüncü süre deneyleri, bu klasik PSO’lardan yalnızca açılıştaki dördünün erken oluşturulduğu seçenekleri de kapsıyor.

Koleksiyonda iki üçgen giriş yolu (normal ve sıkıştırılmış) ve bir piksel bölümü var. Kontur çizgileri klasik PSO kullanıyor. Karıştırma, rasterleştirme ve derinlik durumu sonradan bağlanıyor. Bu gruplama yalnızca içeriği sabitlenmiş bu profil için geçerli. [Microsoft belirtimi](https://microsoft.github.io/DirectX-Specs/d3d/PartialGraphicsPrograms.html) ve [Agility SDK sürüm notları](https://devblogs.microsoft.com/directx/agilitysdk-1-620-retail-and-1-722-preview/) temel alındı.

Oyun yalnızca `ID3D12PipelineState` bekliyorsa kısmi program ona aynı nesne türünü döndüremiyor. Komut kaydı üzerinde denetim, uygun DXIL, doğrulanmış kök imzası, tam sabit durum, yeterli aygıt desteği ve ölçülmüş fayda gerekiyor. Bu deney herhangi bir oyun çağrısını değiştirmiyor.

## Deneyin kapsamı

Karma yöntemde bir kontrol dizisinde 69 çizim PGP’den, üç çizim klasik kontur yolundan geçti. Tam genel program ve karma yöntem için ayrı ayrı 72 çizim, yöntem başına 294.912 piksel karşılaştırıldı. Önceden hazırlanmış klasik PSO’ların iki yolunda da 64 çizim ve yol başına 262.144 piksel karşılaştırıldı. Karşılaştırmalar doğrulama katmanı kapalıyken ve açıkken aynı işlem sırasıyla yürütüldü. İki çalışmada da özgün ve SM 6.0 görüntülerinin 28.672 pikseli eşleşti.

Bu deney yeniden oynatılabilir küçük bir grafik iş yükünü kapsıyor. WARP yazılımsal bir D3D12 aygıtıdır. Özgün oyunun tamamı, bir Unreal Engine oyununun ilk geçişi, fiziksel RX 9070 XT, VRAM, kare üretimi ve gecikme ölçülmedi. AMD PSDB’si WARP süre ölçümünde kullanılmadı.

D3D12 doğrulama katmanında hata sayısı sıfır. 295 bildirimin tümü derinlik kullanmayan çizimlerde kaynak oyunun D32_FLOAT derinlik biçimini korumasıyla ilgiliydi. Kaynağın grafik tanımını birebir karşılaştırmak için bu alanı değiştirmedik. Bildirimler günlükten silinmedi.

### İlk çalışmalarda bulunan sorunlar

- [İlk görüntü kontrolünde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49848711863) yeni WARP sürümünde çizim sonrası okuma başarısız oldu. [Ayrı bağlama testinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49849978066) yedi program bağlandı, ancak bu tek başına görüntü doğrulaması sağlamadı.
- [Bağımsız süreçlerde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49850723177) aynı WARP 1.0.23 ve SDK 621 ortamında SM 6.0 ile dört temel çizim görünür çıktı verdi. SM 5.0 ile ayrı çizgi ve üçgen denemelerinde renkli piksel sayısı sıfırdı. Bunun sürücü içindeki nedeni belirlenemedi. Özgün SM 5.0 yolunu sistem WARP’ında ayrı bir süreçte tuttuk. Hiçbir SM 5.0 ikilisi kısmi programlara verilmedi.
- Okuma tamponunu işlem öncesinde eşledik. CPU, GPU sinyalini ve aygıt durumunu kontrol ettikten sonra veriyi okuyor. Bu bekleme sadece sınama çiziminde. Zaman karşılaştırması çizim, okuma ve beklemeyi kapsamıyor.
- İlk çevrimdışı kayıt denemesinde SDK sınıf kimliği bağlanamadı. Önceki laboratuvar aracındaki gibi kimliği aynı çeviri biriminde tanımladık. Stres durumlarında siyah üstüne sıfır kaynak katsayısı nedeniyle başarılı çizimin boş sanılmasını önlemek için yalnız görünür örnekler kullandık.
- [Aynı yedi durumun SM 6.0 karşılaştırmasında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49851015319) tüm tam programlar eşleşti. Kısmi programlar çizgide farklı sonuç verdi. [Ayrıntılı testte](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49851426183) açık arayüz tanımıyla yapılan bir denemede çizgi hiç görünmedi. Diğerinde 152 piksel farklıydı. Örtük arayüzle 60 piksel farklıydı. İlk ayrışan piksel referansta tamamen boştu, deneyde renkliydi. Aynı koşudaki 63 üçgen çeşidi eşleşti. Çizgiyi atlamak yerine aynı kareyi klasik yolla üretiyoruz. Kısmi programın çizgi topolojisiyle çağrılması ayrıca olumsuz testle engellendi.

## Oluşturma maliyeti

Her turda her boyut için üç yöntemi 12 grupta ölçtük. Her yöntem her seferinde yeni Windows sürecinde ve yeni WARP aygıtıyla çalıştı. Altı olası sırayı önce ileri, sonra geri uyguladık. Üç ayrı karşılaştırma için 108’er süreç, toplamda 324 süreç var. İlk dört durum normal başlangıca, yedi durum iki görüntüleme biçimine ait. Son denemede bu yedi duruma uygulamada bulunmayan 57 karıştırma ve renk maskesi çeşidi ekledik.

Kök imzası, shader ikilileri ve tanımlar ölçümden önce hazır. Ölçüm, koleksiyon ve programların oluşturulmasını, genel programlarda tanıtıcıların alınmasını kapsıyor. Oyunun çağrı sırasına göre ilk istek kontur çizgisidir. Karma yöntemde ilk istek klasik PSO kullandığı için bu sütun tek başına kısmi bağlama kazancını ölçmez. İlk istek tüm istekler süresinin içindedir. Koleksiyon ön hazırlığı ayrı ve toplamın içindedir. HLSL derlemesi, dosya okuma, aygıt kurulumu, çizim, GPU beklemesi ve ekrana gönderim dahil değil. Süreler grup ortancaları, yüzdeler her grupta klasik yola göre hesaplanan değişimlerin ortancaları. Eksi değer daha az zaman veya çevrim anlamına gelir. Ayrı ayrı alınan ortancalar tam olarak toplanmayabilir.

| Durum | Yöntem | Hazırlık (ms) | İlk istek (ms) | Tüm istekler (ms) | Toplam (ms) | Toplam fark | CPU çevrim farkı | Daha hızlı grup |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 4 | Klasik | 0,000 | 0,906 | 1,697 | 1,697 | — | — | — |
| 4 | Tam genel | 0,000 | 1,042 | 3,729 | 3,729 | %125,16 | %122,22 | 0/12 |
| 4 | Karma | 1,550 | 0,793 | 1,013 | 2,563 | %52,03 | %51,27 | 0/12 |
| 7 | Klasik | 0,000 | 0,873 | 1,718 | 1,718 | — | — | — |
| 7 | Tam genel | 0,000 | 1,018 | 6,203 | 6,203 | %262,32 | %253,87 | 0/12 |
| 7 | Karma | 1,594 | 0,777 | 1,099 | 2,711 | %56,97 | %55,58 | 0/12 |
| 64 | Klasik | 0,000 | 0,912 | 2,558 | 2,558 | — | — | — |
| 64 | Tam genel | 0,000 | 1,020 | 47,867 | 47,867 | %1739,01 | %1724,27 | 0/12 |
| 64 | Karma | 1,524 | 0,808 | 3,105 | 4,636 | %80,49 | %79,90 | 0/12 |

CPU için tüm süreçteki çevrim sayısını okuduk. İşletim sistemi ve derleyici önbellekleri temizlenmedi. Bu küçük gruplardan fiziksel kartın kare süresi veya takılma sıklığı çıkarılamaz.

### Dört PSO ile erken hazırlık

İkinci deneyde yalnızca normal açılışın dört PSO’su istek öncesinde oluşturuldu. Sonraki her istek kök imzası, shader içerikleri, giriş düzeni ve sabit grafik ayarlarını içeren tam kayıt üzerinden kontrol edildi. Önbellek dışındaki durumlar klasik yolla oluşturuldu. 64 durumun 60’ı bu dar önbellekte yok.

| Durum | Yöntem | Hazırlık (ms) | İlk istek (ms) | Tüm istekler (ms) | Toplam (ms) | Toplam fark | CPU çevrim farkı | Daha hızlı grup |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 4 | Klasik | 0,000 | 0,879 | 1,626 | 1,626 | — | — | — |
| 4 | Karma | 1,502 | 0,792 | 1,000 | 2,506 | %53,72 | %52,89 | 0/12 |
| 4 | Dört hazır PSO | 1,769 | 0,031 | 0,101 | 1,867 | %13,85 | %13,46 | 0/12 |
| 7 | Klasik | 0,000 | 0,868 | 1,682 | 1,682 | — | — | — |
| 7 | Karma | 1,524 | 0,757 | 1,068 | 2,575 | %58,84 | %57,01 | 0/12 |
| 7 | Dört hazır PSO | 1,780 | 0,036 | 0,232 | 2,027 | %19,41 | %19,10 | 0/12 |
| 64 | Klasik | 0,000 | 0,892 | 2,507 | 2,507 | — | — | — |
| 64 | Karma | 1,563 | 0,786 | 3,076 | 4,647 | %84,14 | %81,47 | 0/12 |
| 64 | Dört hazır PSO | 1,770 | 0,035 | 2,497 | 4,264 | %70,35 | %69,49 | 0/12 |

### Olumsuz eşleşmeleri erken ayırma

Son deneyde önceden bilinen dört durumun dolgu modu, kaynak karıştırma katsayısı ve renk yazma maskesi karşılaştırılıyor. Üç değer hiçbir girişle eşleşmezse tam kayıt hazırlanmadan doğrudan klasik oluşturma yoluna geçiliyor. Eşleşirse tüm tanım yine doğrulanıyor. Aynı kısa özelliklere sahip olup derinlik testi veya vertex shader’ı farklı iki olumsuz örnek de reddedildi.

Bu profilde 64 durumluk denemede tam karşılaştırma sayısı 64’ten 4’e indi. Bu %93,75 oranı yalnızca taranan kayıt sayısındaki azalmadır. 57 ek durum özellikle aynı shader’larla karıştırma ve maske değişimleri üretmek için tasarlanmıştı. Ön eleme de bu farklılıkları kullanıyor. Oyunların isabet oranı veya kazancı buradan tahmin edilemez.

| Durum | Yöntem | Hazırlık (ms) | İlk istek (ms) | Tüm istekler (ms) | Toplam (ms) | Toplam fark | CPU çevrim farkı | Daha hızlı grup |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 4 | Klasik | 0,000 | 0,891 | 1,707 | 1,707 | — | — | — |
| 4 | Dört hazır PSO | 1,836 | 0,032 | 0,105 | 1,952 | %15,19 | %15,31 | 1/12 |
| 4 | Dört hazır PSO + ön eleme | 1,828 | 0,037 | 0,109 | 1,941 | %13,62 | %13,42 | 1/12 |
| 7 | Klasik | 0,000 | 0,884 | 1,677 | 1,677 | — | — | — |
| 7 | Dört hazır PSO | 1,784 | 0,032 | 0,227 | 2,010 | %22,59 | %21,22 | 0/12 |
| 7 | Dört hazır PSO + ön eleme | 1,777 | 0,032 | 0,156 | 1,929 | %14,82 | %15,72 | 0/12 |
| 64 | Klasik | 0,000 | 0,851 | 2,497 | 2,497 | — | — | — |
| 64 | Dört hazır PSO | 1,789 | 0,031 | 2,477 | 4,246 | %69,62 | %69,24 | 0/12 |
| 64 | Dört hazır PSO + ön eleme | 1,750 | 0,038 | 0,964 | 2,715 | %9,53 | %9,28 | 0/12 |

### Sonuçların yorumu

- [İlk bağımsız ölçümde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49851869896) karma PGP yolu dört durumda toplam maliyeti %51,06 artırdı. [İkinci denemede](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49852393839) artış %52,45, son çalışmanın ilk turunda %52,03 oldu. Dolayısıyla bu profil için varsayılan kullanım önermiyoruz.
- Son çalışmanın ikinci turunda dört isteğin toplam çağrı süresi klasikte 1,626 ms, karma yöntemde 1,000 ms ve dört hazır klasik PSO ile 0,101 ms çıktı. Hazır yöntemin çağrı süresi eşleştirilmiş ölçümde %93,78 azaldı. Erken hazırlığı da sayınca süre %13,85 arttı.
- Son turda ön eleme ile dört, yedi ve 64 durum için çağrı süresi sırasıyla %93,71, %90,80 ve %61,11 azaldı. Toplam maliyet sırasıyla %13,62, %14,82 ve %9,53 arttı. Yükleme penceresi yoksa fazladan işi sahnenin önüne koymak takılmayı artırabilir.
- 64 durumda ön elemesiz yöntem tüm tanımları karşılaştırdı ve toplam sürede %69,62 ek maliyet oluşturdu. Ön eleme o maliyeti bu örnekte büyük ölçüde geri aldı. Dört durumun dördü de hazırsa ön eleme neredeyse hiçbir iş kazandırmıyor.

Windows günlüklerindeki ham satırlar her karşılaştırma için yeniden gruplandı. Üç tablodaki 27 satırın süre, çevrim, fark ve kazanılan eşleştirme hesapları bağımsız olarak doğrulandı.

## AMD için çevrimdışı üretim

Çizimden ayrı bir süreçte yedi tam genel programı ve altı üçgen çeşidiyle birlikte bir PGP koleksiyonunu iki bağımsız SODB’ye kaydettik. [Çevrimdışı kayıt](pgp/offline.h) yaşayan COM işaretçilerini dosyaya yazmıyor. Kök imzasını serileştirilmiş haliyle, koleksiyon bağlantılarını anahtarla veriyor. Uygulama kimliği her iki denemede de laboratuvara ait. Gerçek bir oyun için PSDB kaydı yapılmadı.

Önceki [başarısız derlemenin](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49850308767) ayrıntılı günlüğünde AMD çevrimdışı hedefi kısmi grafik programları için gereken Tier 1.0 desteğini bildirmedi. Çalışan aracın çıkış kodu sıfırdı ve SQLite dosyası açılabiliyordu. İçinde derlenmiş değer yoktu. Bu, çevrimdışı hedefe ilişkin bir gözlemdir. Fiziksel RX 9070 XT’nin çalışma anında hangi desteği bildirdiğini göstermiyor.

[Çıktı denetimi](pgp/outcome.py) artık özet satırıyla birlikte adları, sürümleri, tam grup bağlantılarını, anahtarları ve boş olmayan değerleri denetliyor. Bu belirli destek hatasında kısmi çıktı atlanıyor ve tam programlara dönülüyor. Eksik ya da bozuk içerik, başka bir hata veya kimliği belirsiz sonuç aynı istisnaya girmiyor. Altı üçgen ve koleksiyon için görülen 13 hatalı çağrı, tekrarlar dahil sayıldı. On üç farklı grafik durumu yok. Tam yolun yedi durumunda yedi grup, dört AMD anahtarı ve sekiz derlenmiş değer elde edildi. Tam programların başarısı PGP ön derlemesinin geçtiği anlamına gelmiyor.

## Sürücü güncellemesinde önbellek kararı

16 Aralık 2026’daki [AMD sürüm notlarında](https://www.amd.com/en/resources/support-articles/release-notes/RN-RAD-WIN-26-12-1.html) Adrenalin 26.12.1 için Windows sürücü deposu numarası 32.0.32031.5009. [AMD derleyici tablosu](https://gpuopen.com/advanced-shader-delivery-compiler/) ile [paket envanterindeki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49847676420) RDNA 4 derleyicisi 32.0.32029.2010 ve Adrenalin 26.11.2’yi hedefliyor. Derleyici ile yüklü sürücünün sürüm numaraları tek başlarına uyumluluğu göstermiyor.

[Microsoft’un D3DSCR kurallarına](https://microsoft.github.io/DirectX-Specs/d3d/ShaderCacheRegistrationAPI.html) göre aile, desteklenen ABI aralığı ve uygulama profilinin üst 32 biti gerekli. [Yeni denetim](engine/amd_compat.py) özgün üretici makbuzunu, sıralı kayıtları, içerik özetini, araçları ve uygulama kimliğini de kontrol ediyor. Veritabanı salt okunur açılıyor. Aynı isimde dosya veya yalnız bir shader özeti yeterli sayılmıyor.

Windows işinde eski derleyiciyle üretilen dört durumluk gerçek SM 5.0 PSDB kullanıldı. Yeni sürücünün kimliği, ABI ve profil girişleri benzetimdi. Dokuz durumda iki aday incelemeye uygun görüldü. Profil farkı, ABI aralığının iki yönde aşılması, yanlış aile, birden fazla hedef, boş hedef ve ters kayıt sırası reddedildi. Sürücü değişince kurucunun kendiliğinden kullandığı eski kayıt sayısı sıfır kaldı. Sistem önbelleğine yazılmadı. Yeni sürücünün bu önbelleği kabul edip etmediği fiziksel kartta ölçülmedi.

[Motor testlerindeki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49850722988) ayrı SM 5.0 tekrarında 32.768 piksel birebir eşleşti. Açılışta grafik hazırlığının toplam ortancası doğrudan derlemede 14,221 ms, hazır shader’larla 1,589 ms, dört PSO da erken hazırlanırsa 1,744 ms oldu. Son koşulun ilk isteğine 0,047 ms kaldı. Bu deneyin zaman aralığı ve WARP sürümü PGP karşılaştırmasından farklı. Aralarındaki fark PGP kazancı olarak yorumlanamaz.

## Gerçek Unreal Engine arşivlerinde kullanılabilir veri

[Aşama okuyucusu](pgp/ue_scan.py) [önceki dört arşivin](MOTOR-ARSIV.md) tamamını yerel olarak okudu. Dosyaların özetleri, DXIL kapsayıcıları, aşamalar ve arayüz kayıtları denetlendi. Aşağıdaki sayılar arşiv içindeki kayıt sayılarıdır.

| Arşiv | Toplam | SM 6.6 VS | SM 6.6 PS | Eski VS/PS | Diğer aşamalar |
|---|---:|---:|---:|---:|---:|
| Plunder Party SM6 | 2.709 | 592 | 959 | 0 | 1.158 |
| Plunder Party SM5 | 1.478 | 0 | 0 | 1.117 | 361 |
| GenomeTracker SM6 | 3.057 | 599 | 1.153 | 0 | 1.305 |
| GenomeTracker SM5 | 1.497 | 0 | 0 | 1.221 | 276 |
| Toplam | 8.741 | 1.191 | 2.112 | 2.338 | 3.100 |

3.303 SM 6.6 vertex ve pixel shader kaydı bulundu. VS ve PS kapsayıcılarında gömülü `RTS0` bölümü görülmedi. Motorun başka bir yerde oluşturduğu kök imzası hâlâ gerekli olabilir.

Aynı shader haritalarında görülen 150.470 olası VS/PS çiftinden 637’sinin arayüz bildirimleri bu katı karşılaştırmada birebir eşleşti. Arşiv başına benzersiz çiftler sayıldı. Karşılaştırma sıralı semantik adını, indeksini, sistem değerini, veri türünü, yazmaç numarasını, bileşen maskesini ve hassasiyeti kapsıyor. Kullanım maskesi ve interpolasyon dahil değil. Bu ölçüt geçerli bazı çiftleri dışarıda bırakabilir ve hiç kullanılmayan çiftleri içerebilir. Buradan isabet oranı çıkarılamaz. Bu arşivlerden sürücüye gönderilen program sayısı sıfır.

## Yeniden çalıştırma ve kod

```sh
python3 -I -B -m unittest discover -s asd/engine -p "test_*.py"
python3 -I -B -m unittest discover -s asd/pgp -p "test_*.py"
python3 -I -B asd/pgp/ue_scan.py ../reads
```

Son komut [önceden doğrulanan örnekleri](MOTOR-ARSIV.md) ve çözümleyici kaynaklarını bekler. Windows için [PGP iş akışı](../.github/workflows/asd-pgp.yml) ve [motor iş akışı](../.github/workflows/asd-engine.yml) kullanılıyor. Derleyici paketleri ve WARP dosyası çalıştırmadan önce SHA-256 ile doğrulanıyor. Harici oyun varlığı, derlenmiş AMD dosyası veya Microsoft ikilisi dağıtılmıyor.

| Kod | İşlev |
|---|---|
| [fixture.h](pgp/fixture.h), [dc_draw.h](engine/dc_draw.h) | Sabit grafik durumları, aynı geometri ve okuma sınamaları |
| [program.h](pgp/program.h), [pgp.cpp](pgp/pgp.cpp) | Klasik, tam, kısmi ve erken hazırlanan programlar |
| [timing.py](pgp/timing.py), [test_timing.py](pgp/test_timing.py) | Süre, işlemci çevrimi ve sıra doğrulaması |
| [offline.h](pgp/offline.h), [run.py](pgp/run.py), [inventory.py](pgp/inventory.py) | Kaynak, SDK ve çevrimdışı derleme |
| [outcome.py](pgp/outcome.py), [test_outcome.py](pgp/test_outcome.py) | Eksik çıktıyı reddetme ve destek hatası |
| [ue_scan.py](pgp/ue_scan.py), [test_ue_scan.py](pgp/test_ue_scan.py) | Bağlantı ve arayüz sayımı |
| [dc_ci.py](engine/dc_ci.py), [amd_compat.py](engine/amd_compat.py), [test_amd_compat.py](engine/test_amd_compat.py) | Sürücü değişimi denetimi |

Değişiklik yalnızca `arastirma/asd` dalında. Ürün, kurucu, gecikme ayarları, Vulkan NR ve kare üretimi değiştirilmedi.
