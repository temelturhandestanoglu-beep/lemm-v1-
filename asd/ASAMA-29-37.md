# Lemmylevni · 29–37. aşamalardaki takılma çalışması

16 Aralık 2026

**Karar** — Araştırma dalında bir DX12 ölçüm ve iyileştirme adayı var. Cronos 2.0.0.0 için kurulumda kullanılabilir tam grafik profili doğrulanmadı. İlk oynayışta önlenebilen takılma oranı bilinmiyor. Ticari oyuna önbellek kaydı yapılmadı.

## Kodun konumu

[Ürün tabanı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/80a5b85bdaa2525faa8dcd9474da319899d9ee8d) ve [araştırma dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/arastirma/asd/asd) birbirinden ayrı. Aktif 2.1.10 kurucusunu hazırlayan dalın üzerine yazılmadı. [Birleşik kontrol](../.github/workflows/asd-probe.yml) temiz bir kopyada [ürün](probe/runtime.diff) ve [test](probe/tests.diff) değişikliklerini birlikte uyguluyor. Kaynağa göre farkları incelemek için kullanılan bu dosyalar son kullanıcıya yönelik güncelleme paketi değildir. Ürün adayında gecikme ayarı, kare çarpanı, VSync, kare sınırı ve oyun kuyruğu değişmedi.

## 29 · GitHub Actions süresi

[Seçici](ci_scope.py) yalnız bilinen örnek dosyaları değiştiğinde eski, bağımsız Windows deneylerini atlıyor. İş akışı, ortak kod veya tanınmayan bir dosya değişirse bütün laboratuvar çalışıyor. Önceki commit çözülemezse veya elle başlatılırsa da aynı tam denetim uygulanıyor. Tam çalışma isteği için commit iletisine `[full asd]` yazılabilir. Değişen tek dosya `ae_profile.txt` olduğunda da iş akışı tetikleniyor.

| Deney | İlk seçim kaydı ile son çalışan işin bitişi arası | Sonuç |
|---|---:|---|
| [Tam çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49768556947) | 452,55 sn | Seçici, örnek ve 53 adımlı eski laboratuvar geçti |
| [Yalnız kurulum testinin değiştiği çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49769939361) | 145,3 sn | Seçici ve örnek geçti. Eski laboratuvar atlandı |

[Zaman damgaları ve seçili kayıtlar](kanit/49769939361-hazirlik.txt). İlk işin günlük başlangıcından itibaren hesaplandı. Bu iki çalışmada yaklaşık %68 daha az bekleme oldu. Farklı Windows makineleri, kuyruk süreleri ve bir ek dosya testi var. Bu oran tek bir testin hızını veya tüm projenin ne kadar erken biteceğini ölçmüyor.

## 30 · Takılma ölçümü

- Araştırma derlemesinde MSBuild özelliği `LemmyHitchBase=30` kullanılıyor. Bu değer yalnız ölçüm eşiğini belirliyor. FPS sınırı koymuyor. Özellik verilmediğinde ölçüm kodu derleme dışında kalır.
- DX12 ve etkin bir FG takas zincirinde oyun tarafındaki Present girişi ile çıktıdaki Present çağrıları ayrı sayılır. FG yoksa yerel DX12 takas zinciri izlenir. Test sunumları ile eski API köprüleri kapsam dışındadır. Çıktı çağrılarının zamanı, fiziksel ekranın gösterim zamanı veya giriş gecikmesi olarak kullanılamaz.
- Her iş parçacığında iki ayrı sayaç vardır. Bir çağrının aralığı hedefin 1,5 katını aştığında uzun kare sayılır. 30 tabanda sınır 50 ms, 60 tabanda 25 ms. Bitişik uzun kareler tek olaydır. 100 ms ve daha uzun aralıklar ayrıca sayılır. Devam eden bir seri rapor sınırında iki kez sayılmaz.
- Pencere 512 aralık veya 10 saniye dolunca kapanır. İlk çağrıdan önceki iş, zincir kimliği değişirken yarım kalan pencereler ve kapanıştaki son eksik pencere raporlanmaz. Menü, duraklama ve yükleme ekranlarını rota süresine katmamak gerekir. Tek test iş parçacığının başka bir zincire geçişinde sayaç durumu sıfırlanır. Etkinleştirildiğinde her pencerede mevcut günlük sistemine bir satır gönderilir. Bu yolun oyun üzerindeki maliyeti ölçülmedi.
- `slowLemmyPSOus` yalnız görüntü birleştirme ve optik akıştaki üç yerel PSO oluşturma noktasını kapsar. `slowNRus` NR kayıt çağrılarını, `slowHandoffUs` yükselticiye geçişteki bırakma denetimini kapsar. Kaynak süreleri mevcut D3D12 izleyicisinin gördüğü doğrudan CreateCommittedResource ve CreatePlacedResource çağrılarıyla sınırlı. Bu izleyici bazı ayarlarda kurulmaz. Ölçüm için yeni bir sürücü kancası eklenmedi.
- Bu süreler sadece uzun aralığın geldiği iş parçacığında birikir. İç içe geçen çağrıların süreleri örtüşebilir. Çağrı sayıları bütün pencereyi kapsar. Başka bir iş parçacığının işi, oyun motorunun genel shader beklemesi, diskin durumu ve GPU kuyruğu bu sayılardan hesaplanamaz. Sıfır değer bir sorunu elemez. XeFG istatistiği mevcut başarılı durum sorgularından gelir. Sıfırdan farklı sonuç veya devre dışı olma tek başına hata kanıtı sayılmaz.

[Özetleyici](measure/review.py) her koşuda tamamlanmış pencereleri iş parçacığı ve hedef FPS bazında ayırır. Olay/dakika ve eşik üstü ms/dakika üzerinden değişim verir. Gösterdiği P99, pencereler içindeki en yüksek P99 değeridir. Eski loglarda olay uydurmaz. Farklı hedefleri, birden fazla temel kare grubunu ve bozuk satırları karşılaştırmaz. Kontrol hızında kısa koşu 10 olaya yetmiyorsa yüzdeyi bastırır. Bu, istatistiksel güven aralığı değildir. [Doğrulamalar](measure/test_review.py) ve [C++ kayıt biçiminden iki sentetik zaman çizelgesiyle uçtan uca karşılaştırma](measure/check_pair.py) var.

## 31–32 · Derleme ve NR hazırlığı

**Görüntü birleştirme.** Ana x64 projede görüntü koruma shader'ları zaten önceden derleniyordu. Yeni üretici aynı kaynaktan sabit compose CS ile BGRA VS ve PS baytlarını ara dizinde oluşturur. Bu iki yolda işlem sırasında kaynak derleme sayısı 3'ten 0'a iner. Her cihazın PSO oluşturma işlemi devam ediyor. Densify, D3D11 derinlik yakalama ve oyunun shader'ları bu değişikliğin dışında.

**Mochizuki.** Önceki liste yoksa gereksiz ilk klasör taraması yapılmaz. Doğrulanmış listede değişiklik yoksa bitişte tam kopya ve tekrar tarama yapılmaz. Yeni liste gerekirken önce dosya boyutuyla eleme yapılır, gerekli özetlerin tümü bulunduğunda okuma sonlanır. Aynı yolun çelişkili modül boyutları veya özetleri reddedilir. Boş yardımcı önbellek kurulumu atlanır. Modelin kendisi veya yürütme sırası değiştirilmez.

[Önceki ve yeni kaynak kodu](measure/check_nr_pair.py) aynı 260 dosyalı sentetik klasörlerde derleyip çalıştırdık. Aşağıdaki sayılar bellek üzerinde sayılan shader dosyası okuma çağrılarıdır. Windows disk süresi ve NR ağını oluşturma süresi ölçülmedi.

| Dosyalar ve gereksinim | Eski okuma sayısı | Aday | Azalma |
|---|---:|---:|---:|
| Değişik boyutlar, 126 küçük liste | 32.760 | 440 | %98,7 |
| Çoğunlukla aynı boyut, 126 küçük liste | 32.760 | 16.828 | %48,6 |
| Bütün farklı modüller gerekli, tek liste | 260 | 260 | %0 |

253 listenin tamamında çıktı baytları aynıydı. Hazır listenin değişmediği 128 tekrarda klasör taramaları 256'dan 128'e inerken shader okumaları iki sürümde de 128 kaldı. Yeni kodun ayrıca 919 denetimi geçti. Bu değişiklik yalnız liste hazırlama maliyetini düşürebilir. Ağın çalıştırılması veya yeniden kurulması sırasında GPU'nun yaptığı hesaplar değişmedi.

## 33–35 · Oyun profili ve kurulum hazırlığı

[Glidepath incelemesi](ASAMA-33.md) ile [gerçek oyun profillerinin envanteri](ASAMA-34.md) ayrı tutuluyor. Geçici çizim atlama veya oyunun bellek yönetimini devralma eklenmedi.

[Kurulum hazırlığı](install_prepare.py) kapalı laboratuvar dizininde, bağımsız seçilmiş iki MiniEngine sürümüyle sınırlı. Ön kontrol varsayılan olarak yazmaz. 25 program, beş imza, doğru sürüm ve nihai içerik özeti gerekir. Ara çıktı yalnız geçerli içerikle yayımlanır. Mevcut kayıt ezilmez. Tüketim öncesi kaynak ve kayıt tekrar kontrol edilir. [Windows deneyi](install_ci.py) gerçek AE örnek girdilerinden iki SODB oluşturdu. RDNA 2, 3 ve 4 hedeflerinin her birinde, her sürüm için 20 compute ve 4 grafik durumunun 24 grubu ile 48 değeri ilgili referansla aynı çıktı. Yanlış sürüm eşleşmesi engellendi. 12 dosya sistemi testi Windows ve Linux'ta geçti.

Bu aşama gerçek bir oyunu otomatik tanıyan kurucu değildir. Kurulum dizinine, sürücü önbelleğine veya kayıt defterine ticari oyun kaydı yazılmadı. Gerçek bir AMD kartında oyun tarafından tüketim ve fayda ayrıca gösterilmeli.

## 36 · Bellek kullanımı

Yükseltici öncesi foveation yolunda derinlik kaynağı yokken kullanılmayan R32_FLOAT doku yerine türü tanımlı boş UAV bağlanıyor. Gerçek derinlik varsa geçerli boyuttaki önceki doku kullanılıyor. Boyut değiştiren dokular için var olan sekiz yuvalı bekletme düzeni korunuyor. Derinliksiz senaryoda iki çözünürlükte iki tahsis sıfıra, karede altı geçiş dörde indi. İki dispatch de korundu.

| Örnek giriş | Orta profilde çalışma boyutu | İlk kez gereksiz yere ayrılmayan nominal doku |
|---|---|---:|
| 2560 × 1440 | 1984 × 1216 | 9,20 MiB |
| 3840 × 2160 | 3008 × 1856 | 21,30 MiB |

Bu tutarlar boyut × 4 bayttır. Foveation kapalıyken veya derinlik gerektiğinde bu kazanım beklenmez. VRAM'in oyunda ölçülen toplamı değildir.

## 37 · Birleşik denetimler

[Ürün adayı fc76419](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/fc76419c7d869c8d0c846020add74f73ff1d9249) · [GitHub Actions](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49770764898) · [Seçilmiş Windows ve Linux kayıtları ve yerel karşılaştırmalar](kanit/49770764898-urun.txt).

- Temiz Linux çalışma dizininde 32/32 ürün testi geçti. 142 korunan dosya doğrulandı. Sayaç sekiz hedef hızda bir milyon sentetik aralık için bağımsız sıralama ve olay sayımıyla aynı sonucu üretti. Günlük okuyucunun sekiz testi geçti.
- 12.000 karışık Present devrinde ikinci bekleme görülmedi. 30 × 2 kararlı akış benzetiminde milyon adım için ilgili testin ek zaman sorgusu, ayar yazımı ve duraklama sayaçları sıfırdı. Exodus geçişleri için 300.000 zamanlama vakası geçti. Bunlar donanımdaki gecikmeyi veya gerçek XeFG akışını ölçmüyor.
- Yerel karşılaştırmada üretim kodundaki günlük biçimi ve yapay zaman ile 2.000 temel ve 4.000 çıktı aralığı denetlendi. Bilinen iki dizide 100 ve 50 olay doğru ayrıldı. Girdi bilerek böyle üretildi. Bu bir performans sonucu değil.
- Sabit ürün tabanı ve [daha yeni kurucu sürümü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/637b9f0336e16de3ee396d0020b5d48096d554e8) üzerinde ayrı geçici Git dizinlerinde 15 kaynak ve test dosyasının sonuçları birebir eşleşti. GitHub derlemesi yalnız sabit tabanı kullandı. D3D12 ve FG kancalarında, DX menü katmanında ve AmdBridge'de ölçüm blokları çıkarıldığında dört kaynak dosyası da tabanla aynı kaldı.
- Yerel Linux ortamında LeakSanitizer işlem erişimi hatası verdiği için ilgili yerel çalışmalarda sızıntı algılaması kapatıldı. Adres ve tanımsız davranış denetimleri kullanıldı. GitHub Linux çalışmasında yerel istisna uygulanmadı.
- Windows x64'te OptiScaler ve MochizukiNrRuntime birlikte derlendi. Dört API adının iki tarafta bulunduğu ve inceleme için üretilen DLL'de ölçümün seçildiği doğrulandı. Bu denetim DLL'leri oyun içinde çağırmadı. [Önceki ürün derlemesindeki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49762372753/job/153307392335) C++, bağlayıcı ve shader uyarılarıyla karşılaştırmada zaman ve çalışma klasörü çıkarıldıktan sonra 103 uyarı satırı aynı çıktı. Önceden görülen LNK4098 uyarısı da sürüyor.
- Windows WARP'ta üç shader'ın yeni ve eski DXBC çıktıları 892, 668 ve 620 bayt uzunlukta ve birebir aynıydı. Compute ve BGRA grafik PSO'ları oluşturuldu. [Derinlik testinde](probe/foveation_warp.cpp) D3D12 hata ayıklama katmanı açıkken 8 derinliksiz ve 4 derinlikli kare geçti. 503.808 renk, 159.744 derinlik ve 737.280 geri oluşturulmuş piksel denetlendi. Testte bilinen sabit renkler kullanıldı. Oyun görüntüsünde hareket ya da hayalet izi incelenmedi.

## 38 · Tek parça paket için kalan iş

Henüz test paketi oluşturulmadı. Kararı belirleyecek iki veri eksik.

1. Cronos için kurulum anında tam sürümle eşleştirilebilen grafik durumlarını ve gerekli dosyaları doğrulamak, ardından hazırlanan önbelleğin aynı sürücü ve oyun tarafından kullanıldığını göstermek gerekiyor. İlk adımda sürüm uyuşmazlığı çıkarsa o oyun için ASD hazırlığı atlanmalı.
2. Modun kendi değişikliklerini ASD'den ayrı ölçmek gerekiyor. Aynı oyun ve sürücü, aynı kayıt noktası, aynı ayarlar ve aynı ölçüm kodu ile önce tabanı ve yalnız mod düzeltmelerini, uygun profil bulunursa üçüncü olarak mod ve ASD'yi birlikte karşılaştırmak gerekir. İlk geçiş ile sonraki geçişlerin sonuçları ayrı tutulmalı.

[Önceki ölçüm planında](ASAMA-28.md) koşul başına üç veya daha fazla tekrar ve dakikadaki takılma sayısında en az %30 düşüş önerildi. Bu bir hedef. Olaylar seyrekse, eşik üzerindeki süre uzarsa, görüntü bozulursa veya gecikme artarsa yalnız olay sayısıyla karar verilemez. Fiziksel ekran aralığı ve giriş gecikmesi için ayrı ölçüm gerekir.

Modun kendi shader ve bellek değişiklikleri oyun profiline bağlı değil. Bunlar tek başına ölçülebilir. Cronos için profil bulunmadığı sürece kurucuda o oyuna özel ASD'nin etkin olduğu söylenemez.

## Değişiklik kaydı

[Beş geliştirme commit'i ve 14 araştırma dosyası](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/740183b576866531d430fd102ac058615b0ca356...fc76419c7d869c8d0c846020add74f73ff1d9249) aşağıda özetlendi. Sonuç raporuyla birlikte iki yerel karşılaştırma, iki günlük özeti ve rapor dizini de kaydedildi.

| Commit | Değişen alan |
|---|---|
| [5c2b942](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5c2b9422d0b2d0c06be41d55134dd67ef0e766f1) | ASD iş akışı, hangi testlerin çalışacağını belirleyen kod ve testleri |
| [a183248](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/a183248ece64ea78858ed9cae097039bb973bd27) | Glidepath incelemesi, MiniEngine kurulum hazırlığı ve Windows deneyi |
| [2dee57a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/2dee57af4c80b1f9a02d8bd77668c8ab170a0079) | Ürün değişiklikleri, ölçüm ve [ilk birleşik derleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49769545576) |
| [60a38ad](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/60a38ad1955cae299407266b1e29d6f9a318d305) | Bağlantı ile yönlendirilmiş kaynak ve çıktı dizinleri için testler |
| [fc76419](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/fc76419c7d869c8d0c846020add74f73ff1d9249) | Oyun profilleri, ölçüm kapsamı, Linux ürün denetimleri ve Windows WARP görüntü karşılaştırması |

Üründeki 15 dosya iki fark dosyasında saklanıyor. Çekirdekte proje tanımı, D3D12 ve FG çağrıları, DX menü katmanı, AmdBridge, PresentExperimental, ShaderPrep, Foveation, mz_interpose, HitchMeter ve HitchTrace var. Dört test dosyası sayaç, shader hazırlığı, NR listeleri ve derinlik dokusunu kapsıyor.

### Yerel karşılaştırmaları tekrarlama

Sabit ürün tabanına iki fark dosyası uygulandıktan sonra araştırma dalının kökünde aşağıdaki komutlar çalıştırılabilir. `../product` yamalı ürün çalışma dizinini gösterir. Referans commit’i aynı Git deposunda okunabilmelidir.

```sh
python3 -B asd/measure/check_pair.py ../product
python3 -B asd/measure/check_nr_pair.py ../product
```
