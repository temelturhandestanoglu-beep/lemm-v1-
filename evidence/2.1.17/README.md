# Lemmylevni 2.1.17 · Yayın ve devam kaydı

> İlk 2.1.17 paketi arşivde tutuluyor. [Güncel 2.1.17 ana paketi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.17-ekstrapolasyon)

20 Aralık 2026 · [Tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.17/Lemmylevni-2.1.17-Tam-Kurulum.zip) · [Sabit kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.17) · [Yayın](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.17) · [2.1.16’dan farklar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/lemmylevni-2.1.16...lemmylevni-2.1.17)

**İlk yayımlanan dosya** · `Lemmylevni-2.1.17-Tam-Kurulum.zip` · 416.375.334 bayt. Bu sayfanın sonundaki ilk aday aynı dosya adını taşır. İçeriklerini SHA-256 ile ayırt edebilirsiniz.

| Kimlik | Yayın değeri |
|---|---|
| Etiket ve kaynak dalı | `lemmylevni-2.1.17` ve `kaynak/2.1.17` → [`51c9e0a75cec923a9ffc1da4ad832c0cd858244f`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/51c9e0a75cec923a9ffc1da4ad832c0cd858244f) |
| Tam kurulum SHA-256 | `e9aecd6c230df40e8aa04636d447c92cff1534e7b620bffb83d07a9749eaa28e` |
| ZIP içindeki `SHA256SUMS.txt` SHA-256 | `13447e302a83cca1b73b35d8457fb244ec57df02d7d5764fec33c31db9a6ef51` |
| `OptiScaler.dll` SHA-256 | `7592faf972eb45bdc47e3284a89b0352fc15ba211e3d78f393c598209fcbee50` |
| Son kaynak için GitHub Actions | [Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084233) · [Yayın ve yeniden indirme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50641517655) |

## Kapsam ve karar

Bu sürümün çıkış ölçütleri kaynak, CPU, yazılımsal grafik aygıtları ve Windows kurucusu üzerinde kontrol edildi. [RX 9070 XT oyun kayıtları](../2.1.16/oyun-analizi/README.md) **2.1.16’ya** ait. 2.1.17 için fiziksel kartta yeni oyun kaydı bulunmuyor. Görünür izlerdeki değişim, FPS, en yüksek VRAM kullanımı, uzun oturum kararlılığı ve tıklamadan görüntüye gecikme bu verilerden hesaplanamaz.

- **Başlangıç noktaları** · [2.1.16](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/1a44bfe290282808d79ccdfa20b86d04b3a36e81) → [ilk 2.1.17 adayı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4b70075082a1e4716c539b0d56aac73edeeb8408) → [NR ve bellek çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/eb486681e0807d8452eab980671a9a654344601c) → [XeFG ve paket düzeltmeleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/3bb86aeb289d6b5d230c1fb9e0d1c71629004c5d) → [kurulum kontrolü ve son biçim düzeltmesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/51c9e0a75cec923a9ffc1da4ad832c0cd858244f).
- **Korunanlar** · Mevcut gecikme ayarları, beklemenin yerleşimi, VSync, FPS sınırı, kuyruk ve çarpan korunuyor. Hızlı 2 Geçiş’in 2,00 sonucu için bağımsız referans `7c08ee4`. Yeni kaynakta iki aşamanın geçmişi, bellek ömrü ve menüdeki seçenekler ayrıca kontrol ediliyor.
- **Son iki kaydın nedeni** · Bekleme ve sunum kimliklerinde iki hata, kamera ve doku alanlarında iki hata düzeltildi. Geçiş gücünün getirdiği üçüncü RenoDX dosyası eski paket denetiminde yoktu. Altı kaynak girdisinin kimliği sabitlendi. Üç dosya yeniden derlenip gerçek Windows çıktısıyla, ardından kurulan dosyalarla karşılaştırıldı.
- **Denetimlerin korunması** · [Kaynak farkı denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/tests/lemmylevni2/timing_review217.py) beş C++ dosyasındaki yeni farkları yalnızca incelenmiş biçimleriyle geri alıp önceki kaynak özetlerini karşılaştırır. Geri kurma ayrı test dizinindedir. Dağıtılan DLL yeni koddan üretilir.

## Otomatik sonuçlar

| İş | Sonuç ve sınır |
|---|---|
| [XeFG, gecikme, NR ve DX9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084233/job/156250693322) | 26.596 geçerli alan, 24 geçersiz alan, 65.536 kamera yuvası, 65.536 sonlu projeksiyon ve iki kez gönderilen 196.608 sonsuz düzlem örneği. 35.494 sentetik sunum ile kuyruktaki üç ek sunum sınandı. Rapor geciken 28 kısalma örneğinde ek bekleme yok. |
| [Süreklilik](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084233/job/156250693322) | 3.200 köprü birleşimi, 100.000 karışık 30/60 Hz geçişi, 16.000 iki saat kaynağı kullanan kesme ve 24.000 çift aşama geçişi. DX9’da 4.096 kare ile 64 gecikme durumu denendi. |
| [Renk ve hareket](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084233/job/156250693322) | 1.310.720 renk düzeltme denetimi, 129.022 ters hareket ve 131.585 koruma durumu. 2.240 gerçek/hızlı/gerçek dönüşü ve 67.200 güç ayarı değişikliği sınandı. |
| [Vulkan ve önceki sürüm kontrolleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084233/job/156250693363) | [Black Flag referansı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/ac-lock.md) iki ayrı yapay ağ işlevi ve gerçek RenoDX koduyla çalıştı. 2,00’da kopyalı ve doğrudan okuma ile ayarın tekrar 2,00’a getirilmesi toplam 16.035.840 pikselde eşleşti. Girdiler sentetik. |
| [Windows denetimleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084233/job/156250693211) · [Hareket](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084233/job/156250693365) · [1440p](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084233/job/156250693303) · [4K](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084233/job/156250693385) | Yazılımsal D3D12 aygıtında görüntü koruması, HUD, zamansal geçmiş ve hareket denemeleri geçti. |
| [Windows derlemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084233/job/156250693453) · [OpenFG ve OpenSR](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084233/job/156250692889) | Aynı çalışmanın iki arşivi kullanıldı. Model içermeyen derlemenin içindeki çekirdek DLL, ayrıca yüklenmiş DLL ve bağımsız paketlemedeki çekirdek eşleşti. |
| [Tam paket](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084233/job/156256340771) | İki mimaride temiz kurulum, 2.1.16’dan yükseltme, model onarımı ve kaldırma geçti. Önceki INI birebir korundu. 21 kasıtlı bozuk örnek reddedildi. 2.468 dosyanın 2.452’si aynı, 16’sı farklı. Eklenen veya çıkarılan dosya yok. XeFG, XeLL ve AMD kare üretimi DLL’leri aynı. OpenFG ve OpenSR sabit kaynaklardan yeniden derlendi ve ikilileri farklı. |

**İki derlemenin karşılaştırması** · [İlk tam çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50634099422) ve son çalışmanın derleme çıktıları ayrı ayrı paketlendi. Her iki arşivdeki 1.604 içerik dosyasının adı aynı. 1.596 dosyanın tüm baytları eşleşti. Kalan sekiz Windows dosyasının her birinde PE bölüm tablosundaki çalıştırılabilir bölümler (`IMAGE_SCN_MEM_EXECUTE`) ham baytlarıyla karşılaştırıldı. Sekiz `.text` bölümü de aynıydı. Diğer bölümlerdeki farklılıklar nedeniyle dosyaların tümü için birebir eşleşme iddiası yok. Dağıtılan kopya yalnız son derlemeye bağlı.

**Paket doğrulaması** · GitHub’daki model kaynağı 2.1.16 tam kurulumudur. Sabit SHA-256 değeri `8c4e26aa0e1f3637a2d6592381d204520b5cf6f3e5512ead1b16517217d95775`. İki model, iç dosya listesi, tekil adlar, her dosyanın SHA-256 değeri ve CRC denetlendi. Kurucunun 863 dosyayı doğrulanmış kopyalardan oluşturması nedeniyle ZIP ile kurulumdaki dosya sayıları farklıdır. Bağımsız karşılaştırmada yalnız iki model daha önce doğrulanmış bir kopyadan okundu. Windows testi, bağımsız paketleme ve yayın aynı içerik özetini verdi. Yayımlama işi taslağa yüklediği arşivi tekrar indirip bayt bayt karşılaştırdı.

**Ayrı biçim iş akışı** · [Önceki kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50630055888) ve [son kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50635084935) için `clang-format Check` başarısız. İki çalışmada da 62 dosyada 19.823 bildirim var. `XeFG_Dx12.cpp` dosyasına eklenen başlığın oluşturduğu bir satırlık kayma hesaba katıldığında tüm konumlar ve iletiler eşleşiyor. Kilitli üst kaynak dosyaları topluca biçimlendirilmedi. [İlk entegrasyondaki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50634099420) iki yeni satır bildirimi giderildi. Genel biçim denetimi açık kaldı.

**Derleme uyarıları** · Windows derlemesinde önceki kaynakla aynı 17 MSVC uyarısı görüldü. Bunların 15’i FSR sınıflarında kalıtımla ilgili C4250. Diğerleri [sıfıra eşitleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/OptiScaler/dlssnr/amd/VulkanPresentExperimental.cpp#L313) sırasında C4244 ve [donma sayacı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/OptiScaler/upscalers/IFeature.cpp#L318) karşılaştırmasında C4018. İlkinde atanan değer sıfır. İkincisinde 2×–8× için karşılaştırma eşiği her iki türde de aynı değerde kalıyor.

## Teknik kararlar ve kalan ölçümler

- [XeFG düzeltmeleri ve tekrar testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/xefg-latency.md) · [Intel XeSS-FG kılavuzu](https://github.com/intel/xess/blob/main/doc/xess_fg_developer_guide_english.md) girdi alanları ile sunum durumunu açıklıyor. [AMD Anti-Lag 2 belgeleri](https://gpuopen.com/learn/integrating-amd-radeon-anti-lag-2-sdk-in-your-game/) gerçek ve ara kare ayrımını anlatıyor. XeFG tek kareye düşüşü zamanında bildirmiyorsa sonradan gelen rapor yeni sunuma uygulanmıyor. Çoklu çıktı grubunda hangi karenin ekranda gerçek olduğunu yalnız çıktı sayısından çıkarmıyoruz.
- [NVIDIA Reflex 2 Frame Warp](https://www.nvidia.com/en-us/geforce/news/reflex-2-even-lower-latency-gameplay-with-frame-warp/) güncel girişe göre hesaplanmış kamera konumuna ve görünür hâle gelen alanları tamamlayacak veriye dayanıyor. Özellikle yalnız renk aktarılan eski oyunlarda bu bilgiye güvenilemediği için görüntüyü tahminle kaydıran bir yol eklenmedi.
- [Hızlı mod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/hizli-gecis.md) · [Süreklilik](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/il-cont.md) · [Hareket ve HDR](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/girdiler.md) · [Bellek](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/bellek.md) · [Doku ömrü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/lifetime.md) · [Vulkan](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/bridge-reuse.md) · [Hazırlık](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/hazirlik.md) · [DX9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/dx9-opt.md) · [FSR](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/fsr-opt.md) · [SDR](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/renk-opt.md)
- **Sonraki karşılaştırma** · Aynı kayıt, çözünürlük, kaynak FPS ve sürücüyle 2× ve 3× referansına karşı 4×, 5× ve 6× ölçülmeli. Yavaş ve ani kamera dönüşlerinde gerçek kare, ara kare, HUD ve yeni açılan arka plan ayrı incelenmeli. [Ekranda kalma süresi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/display.md) ile [modun kaynak olayları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/51c9e0a75cec923a9ffc1da4ad832c0cd858244f/evidence/2.1.17/olcum.md) eşleştirilebilir. Uçtan uca gecikme ayrı ölçülmeli.

## Depo bakımı

[Geçici derlemelerin temizliği](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50634934705) 18 Aralık 2026 00.00 Türkiye saati öncesindeki 79 tamamlanmış çalışmaya ait 112 geçici arşivi kaldırdı. Toplam 21.461.924.273 bayt (19,99 GiB). Her kaynak 2.1.16 geçmişinde bulundu. Liste `lemmylevni-2-build` ve `open-runtimes` ile sınırlandı. Türkiye saatine göre 18 Aralık’a giren iki arşiv, 2.1.17, güncel dal uçları, etiketler, sürümler, test raporları ve çalışma kayıtları korundu. [Bakım görevi kaldırılınca](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/fe7f20a18a83f12954e2b194099b812cc8f3da3e) ana dalın dosya ağacı önceki hâliyle eşleşti.

<details>
<summary>İlk adayın tarihsel kaydı · 4b700750 · İndirme için geçerli sürüm yukarıda</summary>

## Lemmylevni 2.1.17 · Tam kurulum doğrulaması

20 Aralık 2026 · [Kaynak `4b7007508`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4b70075082a1e4716c539b0d56aac73edeeb8408) · [İş akışı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620) · [2.1.16 ile değişiklikler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/1a44bfe290282808d79ccdfa20b86d04b3a36e81...4b70075082a1e4716c539b0d56aac73edeeb8408) · [Kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/4b70075082a1e4716c539b0d56aac73edeeb8408/lemmylevni/OKU.md)

[2.1.16](../2.1.16/README.md) gerçek oyun referansıdır. 2.1.17 grafik testlerinde WARP ve lavapipe kullanıldı. RX 9070 XT üzerinde yeni oyun oturumu yok. FPS, ayrıntı kaybı, takılma oranı ve tuştan ekrana gecikme konusunda fiziksel ölçüm yapılmadı.

### Doğrulanan değişiklikler

- Yerel DX12’de yükseltmeden önce NR, görüntü ve hareket alanını ayrı doğrular. FFX’te etkin çıktı ile en büyük ayrılmış boyut ayrıştırılır. Geçersiz renk alanında oyunun görüntüsü, geçersiz harekette uygun uzamsal yol korunur.
- Uygun yatay ve dikey sahne kırpmaları ile orantılı küçülmede hazır ağ tekrar kullanılabilir. İki eksenli küçülme 30 saniye sürerse normal dinamik çözünürlük yönetimi devralır. Ani hız değişiminde karar için yeni kararlı örnekler gerekir.
- Frame Reuse’un tek yönlü 1 ve 2 modlarında uygun mevcut aşama korunur. Bölünmüş yol tek ağ geçişi gerektirir. Interleaved ve çift yönlü modlar koruma dışında kalır. Geçişte geçmiş sıfırlanır. Geçersiz iş, eski görüntü ve sonuçsuz geçiş yeni bir koruma kararını başlatamaz.
- Bellek uygunsa sık kullanılan tek yedek için üst sınır 200 MiB’den 256 MiB’ye çıkabilir. Gerektiğinde tamamlanmış yedek bırakılır ve bütçe yeniden okunur. Desteklenen Windows yolunda etkin mod korumaları için PSO hazırlığı arka planda çalışır. Oyunun shader arşivini derlemez.
- Yeni profillerde seçenek otomatik. 2.1.16 profilinde kayıtlı `false` korunur. Seçenek Insert → NR → Gelişmiş → Performans ve gelişmiş → Otomatik NR süreklilik koruması altında. XeFG, gecikme, VSync, kuyruk, FPS sınırı ve çarpan ayarları değişmedi.

### Test sonuçları

Dokuz iş başarılı oldu. 2.468 kurulum dosyasından 2.455’i aynı kaldı. Üç FG ve gecikme kitaplığı ile 2.088 NR dosyası 2.1.16 ile birebir eşleşti. OpenFG ve OpenSR aynı kaynaklardan yeniden derlendi ve ikililerinin baytları farklı. Eski dal için ayrılan ayrı kaynak işi bu dalda uygulanmıyor. Mochizuki çalışma zamanı Windows derlemesinde üretiliyor.

| Kontrol | Sonuç |
|---|---|
| [Süreklilik ve bellek](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979100047) | 3.200 köprü ayar birleşimi, 100.000 karışık geçiş ve 30/60/100 Hz kalıcı küçülme kontrolü geçti. 107 dosya için 2.1.16 karşılaştırması yalnız süreklilik varsayılanı, açıklaması ve sürüm yazılarına izin veriyor. |
| [Vulkan ve kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979100175) | Bir milyon tampon sınırı örneği ve 28.672 Frame Reuse kaydı geçti. lavapipe üzerinde iki biçimde 18 renk ve hareket aktarımı denendi. Bu kopyalama testinde yapay ağ işlemi kullanıldı. |
| [Windows beklemeleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979100084) | DX12 gözlem aracı ve WARP bekleme kontrolleri geçti. |
| [Hareket ve ön hazırlık](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979099934) | PSO hazırlığı açık ve kapalıyken 50 FP16 görüntü ve 20 HUD maskesi birebir aynı. DRS karşılaştırması 2.1.16 kaynağını kullandı. |
| [1440p](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979100187) ve [4K](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979100101) | WARP sahne ve renk kontrolleri geçti. |
| [Windows x64](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979099969) ve [OpenFG ve OpenSR](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979099715) | İkili dosyalar aynı kaynak çalışmasından alındı. |
| [Tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155983709870) | 32 ve 64 bit kurulum, yükseltme, onarım ve kaldırma kontrolleri geçti. Kasten bozulmuş 14 örnek reddedildi. |

Yerelde 52 grup yeniden geçti. Bunlara ek olarak 6 milyon dinamik çözünürlük karesi, 10 milyon rastgele tampon değişimi, 4.096 eşzamanlı PSO devir denemesi ve hızlandırılmış 30 günlük bellek senaryosu çalıştı. 2.592.000 geçişte 720 bütçe daralması ve 720 tahliye görüldü. Yerel C++ testlerinde ptrace kısıtından dolayı sızıntı denetimi kapalıydı. GitHub’da aynı istisna kullanılmadı.

### Ne kadar fayda ölçüldü?

2.1.16 Cronos günlüğünün 75 kaydı ve 74 aralığı kullanıldı. Gerçek kaydın 1708×960 renk ve 2560×1440 hareket düzeni, eski ve yeni bellek politikalarında ikişer tahsis ve 73 yeniden kullanım verdi. Daha yüksek çözünürlük için aynı sıra benzetildi. 2560×1440 renk ve 3840×2160 hareket örneğinde tahsis sayısı 38’den 2’ye düştü. Renk ve hareketin ikisi de doğal 4K olduğunda bellek sınırı yedeklemeye izin vermedi. Bu tablo FPS kazancı ölçmez.

[Uygulama koşulları ve önceki testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/4b70075082a1e4716c539b0d56aac73edeeb8408/evidence/2.1.17/README.md)

### Teslim edilen arşiv

- `Lemmylevni-2.1.17-Tam-Kurulum.zip` · 416.322.054 bayt
- Teslim kopyasının SHA-256 değeri `ff9a3e267cbc0c1e58fbed3f09cd652811ac8c47fe6c27995784681a48579941`
- Windows test ZIP’inin SHA-256 değeri `D1C21C3287DFC9A22BCA2C7AEB799BF4938D8460E0D82E8933D6E697C0D69DA1`
- Her iki paketteki `SHA256SUMS.txt` özeti `b8fa2df8bdd2f7ee40eb118ca685844dcdbb317c868a5930260582edcd2b06b9`

ZIP arşivleri oluşturma zamanı gibi üst veriler içerir. Dosya listesinin ve 1.604 içerik dosyasının özetlerinin yer aldığı bildirim iki arşivde de birebir aynı. Teslim kopyası doğrulanan işin iki derleme çıktısından ve 2.1.16 ile aynı özete sahip iki Mochizuki modelinden oluşturuldu. 1.605 kayıt için ad, CRC ve içerik denetimi geçti. Bu kayıt GitHub sürüm etiketinden bağımsızdır.

Ayrı [biçim denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854617) 2.1.16 ile aynı 62 dosyada, dosya başına aynı sayıda toplam 19.823 bildirimle başarısız. Değişen C++ satırları ek biçim bildirimi üretmedi.

</details>
