# Lemmylevni 2.3.0 final

Bu tam kurulum paketi, 2.2.0 candidate.4 temelinden devam eden özel Lemmylevni
çekirdeğini, Mochizuki NR'yi ve mevcut API köprülerini birlikte taşır. Menüde
`Lemmylevni 2.3.0 final` görünmelidir. `final` kaynak ve paket sürüm kimliğidir;
fiziksel RX 9070 XT veya bütün oyunlar için ölçülmüş performans sonucu değildir.

## Kurulum ve yükseltme

1. Oyunu ve önceki kurulum aracını kapat.
2. Arşivin tamamını oyun klasöründen ayrı bir klasöre aç.
3. `KUR.bat` ile oyunun gerçek çalıştırılabilir dosyasını seç. Kurucu mimari ve
   API yoluna göre gereken dosyaları yerleştirir.
4. Önceki C4 kurulumu varsa aynı oyunu seçerek yükselt. Kullanıcı ayarları ve
   özel model dosyaları korunur.
5. Sorunlu kurulumda onarma veya geri alma yolunu kullan. `KALDIR.bat`, önceki
   dosyaları geri yüklerken sonradan eklenen kullanıcı modellerini ve güncel
   NR/ANR/OptiScaler/MFG ayarlarını korur.

Bir oyun dosyasını başka bir mimarinin DLL'iyle elle değiştirme. MFG Unlocker
x64 bileşenidir; bu teslim bir x86 MFG DLL'i eklemez. x86 oyun köprüsünün mevcut
x64 yardımcı runtime dizinine yerleştirme yolu korunur.

## Bu teslimdeki kapsam

- Native D3D12 derinlik yakalama; kaydedilmiş komut, fiziksel gönderim,
  snapshot ve tüketici lease sahipliğini ayrı kanıtlarla izler. Meşgul optional
  depth slotu oyunun kuyruğunu bekletmez.
- NR bellek baskısında A/B kaynak anahtarları arasında geri dönüldüğünde
  gösterilen neden ve kalan retry süresi ilgili anahtara aittir. Admission,
  bellek yoklama aralığı ve ayırma stratejisi değiştirilmez.
- Agility SDK yükseltme seçimi, `D3D12_OptiScaler/D3D12Core.dll` bulunmadığında
  veya normal bir dosya olarak doğrulanamadığında eksik SDK yolunu kullanmaz. Bu koruma
  sürüm yükseltmeyi kendiliğinden açmaz.
- F5 Match/Smooth çalışmasında aynı çıktıyı korumayı amaçlayan maliyet
  iyileştirmeleri bulunur. İki shader girişi de yeniden derlenir ve çekirdeğe
  bağlanan bytecode doğrulanır; bu işlem ölçülmüş FPS kazancı değildir.
- MFG Unlocker **1.7.2**, resmi ZIP/DLL özetleri ve mevcut export sözleşmesiyle
  doğrulanarak paketlenir. Özel OptiScaler çekirdeği korunur; resmi fork DLL'i
  bunun yerine kopyalanmaz.
- Mevcut XeFG çıkışı, Streamline → XeFG yolu, ANR B20 ve x86 köprüleri korunur.
  Yeni deneysel standalone NVIDIA XeMFG veya yeni host-provider yolu varsayılan
  olarak etkinleştirilmez.
- NR çözünürlüğü, model/kalite seçenekleri, Fast/Interleaved varsayılanları,
  FG çarpanları ve Türkçe arayüz tercihleri korunur.

Seçilen kuyruk, zamanlama ve Vulkan düzeltmelerinin son doğrulaması sürüm
kabulünün bir parçasıdır. Bu alanların test sonucu, kanıtı tamamlanmadan
oyun uyumluluğu iddiasına dönüştürülmez; güncel durum sürüm belgelerinde yazılır.

Ayrıntılı değişiklikler `2.3-YENILIKLER.md`, oyun/API kapsamı `FG-UYUMLULUK.md`,
kalan doğrulama sınırları `KNOWN-LIMITATIONS.md` dosyasındadır.

## Daniel / NeuralHub

Kullanıcının Daniel runtime'ı veya özel FG modeli bu paket tarafından
değiştirilmez. Önceki doğrulanmış NeuralHub yükleyici arşivi `Ekler/` altında
isteğe bağlı yardımcı olarak bulunur. Bu arşivin bulunması Daniel runtime'ının
oyuna kurulmuş veya oyunda doğrulanmış olduğu anlamına gelmez.

Mod, çekirdeğin yanındaki `DanielMFG/runtime/neuralhub_host.dll` ve
`DanielMFG/data/index.ini` konumlarını, ardından mevcut NeuralHub kurulumunun
kayıtlı yollarını arar. İçe aktarılmış FG modeli ve `index.ini` içindeki `[fg]`
kaydı birlikte gerekir. Özel Daniel modeliyle fiziksel GPU kabulü bu paket
kimliğinden çıkarılamaz. Kurulum adımları `DANIEL-KURULUM.md` dosyasındadır.

## Kaynak ve doğrulama

`SOURCE_REVISION.txt` teslimin kaynak commit'ini belirtir. `BUILD-INFO.json`,
kurucu manifesti ve `evidence/2.3.0/` aynı kaynak kimliğine bağlanır. Altı sahipli
Windows bileşeninin her biri için ayrı build raporu gerekir; eski ikili dosya
yerine sürüm etiketi yazılması kabul edilmez.

CPU kanıtı gerçek workflow komutlarının çıktısıdır. Windows/WARP, fiziksel
GPU ve oyun sonuçları kendi kapsamlarıyla ayrı tutulur. Ölçüm yöntemi
`OLCUM.md`, kaynağın geçmişiyle geri kurulması `SOURCE-RECOVERY.md` içindedir.

