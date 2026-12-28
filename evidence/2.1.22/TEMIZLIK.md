# Dağıtım temizliği ve geçiş

2.1.21 tam ZIP’i 425.775.609 bayt, açılmış dosyalar 797.933.525 bayt, 2.004 fiziksel giriş ve 2.003 özet içerir. 37 özet yolunda büyük ASCII I var. 2.1.22 için kurulumdan bağımsız liste kilidi 1.336 özet ve 1.337 giriştir. Git karşılaştırma tabanı `9532cdcd5d791e10b106ff6b1c886a3a044bd35a`.

| Grup | Kullanım incelemesi ve karar | x86 ve x64 başına |
|---|---|---|
| experimental_lighting/GatherCS.cso ve ResolveCS.cso | Deneysel derleme artığı. Proje girdisi, etkin yükleyici veya kurulum kuralı yok. Kaynak ve aşamaya kopyalama kaldırıldı. | Kuruluma hiç girmedi. ZIP verisi −4.068, açılan dizin −17.916 bayt. |
| 1.477 eski yol | aco altında int4, optimized, small-optimized ve iki varyant, ayrıca üç kök int4 ağacı. MochizukiNrRuntime katmanları sıfır, nr_runtime optimize seçiminde kaliteyi sabitler. PrepareRdna4 yalnız r4-small ve r4-silver kullanır. Eski bağımsız geliştirici testleri korunur. | Aşağıdaki 54 kayıt ile toplam −204.305.821 bayt. |
| 54 eski ACO kaydı | aco/records içindeki 120 anahtarı arşivdeki kaynaklarına çözülmüş SPIR-V dosyalarının FNV anahtarları ile eşleştirdik. 54 anahtar yalnız eski ağaçta bulunuyor. 66 kayıt kaldı. | Aynı toplama dahil. |
| 863 kopya hedefi ve kurulum yardımcısı | Eski kaynaklara bağımlı 27 etkin hedefi artık fiziksel saklıyoruz. 836 hedef emekli yolların içinde. Artık dolaylı hedef yok. Kurulum için NrCopies.ps1 ve nr-copies.txt gerekmiyor. Eski arşiv okuyucuları tutuldu. | Kopyalar için ikinci kez tasarruf sayılmadı. |
| Dokuz x86 bağımlılığının ikinci yerleşimi | OptiScaler64 ile altındaki OptiScaler dizininin arama sırası ve tüm API başlangıçlarında eşdeğerlik kanıtı yok. Sürücü kütüphanelerini yerinde tuttuk. | Eski 207.033.336 bayt için tasarruf iddiası yok. |
| Menü ve geliştirici kaynakları | Eski çalışma zamanı seçimlerini sabitleyen üretim ve test yolları ile INI geçişleri ayrı tutuldu. Otomatik #502 ve Superior menüye girmedi. Boiling Filter yalnız isteğe bağlı gelişmiş bir ayardır. Çeviri anahtarları üretilip Türkçe kapsamı sınandı. Güvenle kaldırılabilecek ek bir kullanıcı seçimi saptanmadı. | Görüntü profili veya varsayılan değişikliği yok. |

## Doğrulama

- `tools/layout222.py` model içermeyen 2.322 girdide eski 1.531 özeti doğrular ve yeni geçici dizine yalnız 791 dosyayı kopyalar. Önceki ZIP’ten iki doğrulanmış model eklenir. `sade217.py` fiziksel farkları, paket karşılaştırıcısı ve `inventory222.py` 793 etkin mantıksal hedefi denetler. Üretim derleme araçları ve imza kontrolleri korunur.
- `lemmylevni/nr-retired.txt` tam göreli yol listesi ve SHA-256 envanteridir. Sabit liste özeti, kurulum listesi, eski makbuz ve diskteki dosya birlikte denetlenir. Dosya kaldırma ile yeni makbuz aynı kurtarma işlemine girer. Dizinler topluca kaldırılmaz. `retire222.ps1` belirsiz sahiplik, değiştirilmiş dosya, kesinti, geri alma ve kesinleşmeyi sınar. 2.1.19/20/21 içerikleri ve iki makbuz biçimiyle yerelde altı ayrı doğrulama yapıldı.
- `inventory-222` CI çıktısı ZIP üyelerini, kopyaları, yeni model içermeyen derlemeyi, çalışma zamanlarını, açılmış paketi ve geçici oyunlar üzerindeki gerçek x86/x64 kurulumlarını ayrı TSV olarak verir. Temizlik öncesi ara liste eski ağaçları ekleyip yeni yolları uyarlayan, manifest hariç hesaplanmış bir izdüşümdür. Ayrı dağıtım değildir. Nihai boyutlar aynı koşunun INVENTORY ve ARCHIVE satırlarındadır. Kurulum rakamları dosya uzunluklarıdır. Sıkıştırma, NTFS küme tahsisi, RAM, VRAM ve oyun hızı birbirine çevrilmez.

### Kaynakta kalan eski ağırlık üreticileri

MochizukiNrRuntime.cpp'deki özel MakeSmallOptimizedWeights ve MakeOptimizedWeights işlevlerini çağıran hiçbir üretim yolu yoktu. MakeInt4Weights yalnız ilkinden çağrılıyordu. Üçü de üretimden çıkarıldı. Etkin MakeWeights, PrepareRdna4, sınırlı okuma ve bağımsız üçüncü taraf dönüştürücü korundu. memory213 önceki iki dönüştürücü denetimini ters uygulanan 2.1.21 kodunda, tek etkin dosya yazma denetimini yeni kaynakta yapar. model211 ve rdna4_219 üretimden alınan işlevi yeni bitiş sınırıyla derler. Dört denetim de geçti. Derleyicinin kullanmadığı işlevlerin kaldırılması için ayrıca bayt tasarrufu hesaplanmadı.
