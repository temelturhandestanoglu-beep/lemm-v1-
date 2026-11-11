# Lemmylevni 1.4.0 — sahiplik, kare kanıtı ve stabilizasyon

Kullanıcının 3–7 numaralı talepleri, yalnız yeni efekt değil mevcut özelliklerin birlikte doğru çalışmasını gerektirir. İnceleme tabanı 1.3.7 `7802bba`. Ayrıntılı kanıtlar controller çalışma alanındaki `research/gears.md` ve `research/integration.md` dosyalarındadır. E-Day günlükleri iki tarihsel çalıştırmayı doğrular; çökme anı/dump eşleşmesi yoktur. Aşağıdaki kaynak kusurları genel düzeltmelerdir, E-Day'in kesin kök nedeni diye etiketlenmez.

## Tasarım kararı

Kırık sahiplik ve geçmiş sınırlarını düzelt. Yeni filtrelerle kaynak hatalarını örtme. Veri mevcut değilse o kareye ait olduğunu iddia etme. Mevcut renderer/FG mimarisini veya vendor sürümlerini yeniden yazma. Kontrol ve sahiplik düzeltmeleri tüm uygun oyun yollarında, oyun adı listesine bağımlı olmadan uygulanır.

## Bağlayıcı sözleşmeler

- Mochizuki tek NR motoru; MFG Unlocker 1.7.0.1145, XeFG 1.3.1.78, XeLL 1.3.2.10 ve XeFGFlipQueue=off korunur.
- Bir COM referansı yalnız onu alan sahibince bırakılır; referans sayısı sahiplik kanıtı değildir.
- `UINT64_MAX` fence değeri cihaz kaybıdır. Event uyanışı hedef fence tamamlanması değildir. Timeout/Signal/registration hatası başarı değildir.
- Bekleme kendi kuyruk/aygıtına aittir; başka swapchain'in global son aygıtı kanıt olmaz. Başarısız beklemeden sonra bekleyen kaynaklar serbest bırakılmaz.
- Aynı boyut aynı kaynak anlamına gelmez. SourceStamp kimliği/nesli, HUD giriş türü, warp/grid ve model/ayar nesli ilgili geçmişleri ayırır.
- Eksik/kapalı/geçersiz depth için önceki gerçek depth güncel sayılmaz. Sentetik/held/fresh durumları karıştırılmaz.
- SDR kanıtı aynı kaynak ve nesle aittir. Başka zincirin global renk uzayı ve geçersiz varsayılan enum RGB10'u SDR yapamaz.
- Network-only, kabul edilmeyen model işi ve runtime passthrough tüketici efektlerini gerçek NR sonucu gibi çalıştıramaz.
- FG tarafından üretilen kare ve TEST çağrısı, gerçek kaynak karesi/history ilerlemesi sayılmaz.
- Windows/GPU/oyun çalıştırılmadığında CPU/SwiftShader/derleme sonuçları bu kapsamla raporlanır.

## Düzeltme grupları

### Yaşam döngüsü

Wrapped swapchain'in son Release'inde kilit guard'ı nesneden önce yıkılmalı. GPU idle beklemesi gerçekten kurulmalı, kendi kuyruğunun aygıtını kullanmalı ve sonlu sonuç denetimi yapmalı. FG resize/release çağrıları hata sonucunu yutmamalı. GetBuffer ile alınan referans bir kez bırakılır; oyun veya SDK'ya ait referansları sayıdan çıkarıp zorla tüketen döngüler kaldırılır. Değişiklik sırasında mevcut preserve-swapchain tercihinin açık sözleşmesi korunur, sızıntıyı başarı diye gizleme. GPU işi belirsizken release gereken nesneler için mevcut güvenli retirement davranışını kullan; yeni bir yol gerekiyorsa kapsamı yalnız bu sahipliğe sınırla ve nedenini raporla.

### Kaynak ve kılavuz sürekliliği

İlk güvenli politika, yeni gerçek depth yoksa son depth'i güncel veri olarak yeniden kullanmamaktır. Kısa capture boşluklarını destekleme gerekiyorsa bounded aynı-kaynak hold ayrı durum olmalı ve residual history'yi gerçek güncel guide olarak yetkilendirmemeli. Kaynak/depth enablement değişimi hold'u kesin geçersiz kılar. Gerçek Present girdisi copy/capture/both-off sebebiyle atlandığında gerçek kaynak sahibi mevcut Bypass mekanizmasını çağırır. Generated-output, TEST ve farklı zincir etkilenmez. Aynı boyutlu kaynak/HUD/grid değişimi palette epoch'u döndürür; normal pan döndürmez. Residual geçmişi ayrıca hazırlanmış model ve ayar nesliyle bağlanır.

### Renk ve model kabulü

Kaynak transferi üç durumludur: bilinmiyor, SDR, SDR değil. Kanıtın kapsamı ve nesli kontrol edilir. 8-bit mevcut format politikasını kaynakça belgeli şekilde koru; açık non-SDR kararı üstün gelir. Kanıtsız 10-bit SDR-only işlemlere girmez; x86 wire'da olmayan transfer uydurulmaz. Fallback/network-only için modelden sonra çalışan residual, ColourGuard, SourceDetail, LUT, HUD restorasyonu ve compose ancak doğru kabul kararından sonra çalışır. Önceden kaydedilmiş consumer listesine sadece sonradan false raporlamak yetmez; submit sınırında hangi listenin çalıştığı gerçekten kontrol edilmelidir. Kaynak/guides gerekli sahiplik ve covering fence işlemleriyle korunur.

### x86 formatı

Host aynı pencere/ebatta bile biçim değişimini uygular. Başarısız GetDesc/Resize/Build Ready döndürmez. BGRA/RGBA/RGB10 dönüşümü icat etmez; producer'ın müzakere ettiği biçimi kullanır. Aynı ebat/biçimde producer nesli yenilenmesi ilgili geçmiş için kesintidir.

## Kabul

Üretim helper veya doğrudan çıkarılmış üretim kararlarını çalıştıran testler: son Release ASan; fence sentinel/erken event/timeout/Signal/registration/başarı; iki kuyruk/aygıt izolasyonu; sahip olunan tek Release; source A→B, eksik depth, disable/re-enable; atlanan gerçek kare ve dokunulmaması gereken TEST/FG; SDR/HDR zincirleri; palette/residual nesil değişimi ve normal pan; network-only+aktif LUT, kabul edilmiş fallback ve gerçek NR; x86 aynı ebat farklı biçim, GetDesc/Resize hatası ve nesil değişimi. Var olan renk, kaynak ayrıntısı, HUD, continuity ve ABI testleri geçmeli. Fiziksel GPU'da gerçek görüntü/pacing ve E-Day sonucu açıkça ayrı kalır.

## Explicit pipeline-stage compatibility follow-up

The live D3D12 dual-feature route calls EvaluateStage with explicit source/destination, but EvaluateAtSeam currently ignores those parameters and returns through AmdBridge::Before using NGX Color; g_nr.wroteTarget remains false. Correct this separately after actual submit admission is available. The explicit stage input must reach the runtime; the chosen stable stage output must be populated or caller fallback retained; exact source state/encoding and original parameter restoration stay valid. Ordinary pre-SR, actual active dual stage and FSR_RR composed source must select one intended NR placement per frame, without a raw configuration flag falsely proving the arrangement exists. Preserve distinct native Vulkan and inactive post-upscale behavior. Evidence: research/seam-routing140.md.


### Caller-scope ruling from the concrete audit

IFeature_Dx12::Evaluate also serves DX11→DX12 and Vulkan→DX12 bridges and the enlargement recursion. Both bridges already own their Before/Evaluate/Restore seam. Introduce an explicit default-preserving placement request for native NGX SuperSampling/RayReconstruction; decide ordinary versus between-halves placement after actual pipeline Setup. The two-argument entry preserves existing bridge invocation and enlargement behavior and adds no second NR call. FSR_RR retains its composed seam. Corrected explicit between-halves placement is qualified for that explicit NGX request; this does not constitute all-API placement validation or a bridge interop/list-wrapping redesign. Test the bridge/default and enlargement exclusions as well as the requested positive route.

Repeated addresses and logical recording generation alone do not prove unchanged source pixels. If no intervening-write proof is available, repeated evaluation must copy the current original source and decline duplicate neural recording, never reuse a prior enhanced result.
