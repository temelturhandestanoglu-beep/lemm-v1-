# Lemmylevni 1.1.6: iş emri (1.1.5 üstüne, stabilite + seçilmiş yenilikler)

Bu belge kendi başına yeterlidir. Tasarım kararları verilmiştir. Senin işin **uygulamak, test etmek, derlemek,
paketlemek**. Alternatif önerme, kapsam genişletme. Bir adım burada yazıldığı gibi uygulanamıyorsa (metin
bulunamıyor, imza farklı, derlenmiyor, kaynak commit'teki yapı bizde yok) en yakın eşdeğerini uydurma. O maddeyi
durdur, dosya ve satırla raporla, sonraki maddeye geç.

Kurallar:
- **Hata düzeltmeleri (A, B, F1, F2, F4) varsayılan olarak etkindir**; davranış değiştirmeleri amaçlıdır. Her biri
  için önce 1.1.5 tabanında **RED** veren test, sonra değişiklik, sonra **GREEN**.
- **Yeni özellikler (C2, F3) varsayılan KAPALI** gelir ve her birinin bir **kapalı-eşitlik testi** vardır: kapalıyken
  davranış 1.1.5 ile aynı.
- Görüntüyü varsayılan olarak değiştiren hiçbir şey yapılmaz. Çözünürlük düşüren hiçbir yöntem eklenmez.

---

## 0. Başlangıç durumu ve genel kurallar

- Taban: `kaynak/1.1.5`, commit `b885f390ef6a8266ad364555c2e809855eb46ef7` (ağaç `b937e4c86efee330409c3d29990e09e9afa860a1`).
- Çalışma dalı `work/lemmylevni-1.1.6`, bu commit'ten açılır. Yama yedeği `work/lemmylevni-1.1.6-yamalar`
  (`0001-K0-...patch` …, `series`, `SHA256SUMS`; uzak baytlar geri okunup doğrulanır). `kaynak/*` dalı açma, `ana`'ya
  dokunma; sürüm sonunda bunları Claude yapar.
- Sıra: **K0 → A1 → A2 → B2 → B3 → B4 → B5 → B1 → A3 → A4 → A5 → A6 → A7 → A8 → A9 → C1 → C2 → F1 → F2 → F3 → F4 → D → Rapor.**
  Her madde ayrı commit (`A1: ...`). Her madde bitince commit'i ve yamayı GitHub'a gönder, geri okuyup doğrula,
  sonra sonraki maddeye geç.
- Bir madde 2 denemede kabul edilmezse `git revert` ile geri al, rapora yaz, sonrakine geç. Saat sınırı yok.
- Her madde sonunda bütün CPU grupları yeniden koşar (`packaging/v115/run_cpu.py` düzeninde; 1.1.6 için betiğin dal
  adı denetimini `work/lemmylevni-1.1.6` olarak güncelle). `--workers 2`. Kaynak sabit yolda derlenir
  (`/workspace/lemmylevni-src`).
- Yasaklar:
  - NVIDIA, ANR ve Daniel ikililerini depoya koyma. Daniel'e yama yapma.
  - MIT lisanslı Mochizuki çalışma zamanına (`OptiScaler/dlssnr/backend/mochizuki_runtime/`) GPL kod girmez. B ve F
    maddelerindeki janblade F5 / OptiScaler kodu ve C maddelerindeki wilsjo2 kodu GPL-3.0'dır; yalnız
    `OptiScaler.dll` tarafına girer.
  - TheAutomatic depolarından (PolyForm Noncommercial) hiçbir kod alınmaz.
  - force-push yok. Yeni `HostProgress::Call` veya `GuideProgress::Call` sarmalayıcısı ekleme.
  - Test edilmeyeni "doğrulandı" diye yazma. Windows, GPU ve oyun testi senin ortamında yok; rapora öyle yaz.
- Sohbet ve kanıt boyutu (önceki iki sohbet bu yüzden kilitlendi):
  - Uzun çıktıyı sohbete basma; dosyaya yaz, sohbette yalnız özet satırı.
  - Tek kanıt dosyası en çok 200 KB, bir maddenin bütün kanıtları en çok 2 MB. Bütün ağacın hash listesini
    commit'leme; yalnız değişen dosyalar ve ağaç kimliği.
  - Disk dolmasın: her CPU grubu bitince o grubun derleme çıktısını sil, sonuç JSON ve günlükleri tut.
- Upstream kaynaklar (yalnız okumak için klonla):
  - `https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass` (etiket `v0.1.40`)
  - `https://github.com/optiscaler/OptiScaler` (`master`)
  - `https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass` (etiket `v0.10.1`)
  Upstream kodu **kopyalanmaz, uyarlanır**: bizim kod farklı yerlerden değişti. Her uyarlama commit mesajına
  `Ported-from: <depo>@<commit> (adapted)` satırı ve "alınan / atlanan parçalar" listesi yazılır.

## K0. Sürüm

- Ürün sürümü `1.1.6` (DLL FileVersion, kurucu, OKU, ölçüm başlığı). `1.1.5` sabit yazılmış bütün sürüm testlerini
  güncelle. Ölçüm başlığı (A5) sabit metin değil, derleme sürümünden gelir.

---

## A. Stabilite

### A1. Mochizuki dosya denetimi kurulu sürüm numarasını reddediyor (öncelikli)

Kök neden (Claude doğruladı): `OptiScaler/dlssnr/backend/NrEngineAssets.h` satır ~165–171 `product_version`
değerinin tam olarak `"1.1"` olmasını istiyor; kurucu 1.1.2'den beri gerçek sürümü yazıyor
(`installer/h024/components.ps1:213`, `installer/h024/v156-metadata.ps1:25`, `installer/h024/transaction.ps1:965`;
paket ağacında `packaging/h024/overlay/installer/h024/...`). Sonuç: menüde Mochizuki'ye geçiş kapalı
("Mochizuki kullanılamıyor…"), native Mochi yolu başlangıçta reddediliyor.

1. `NrEngineAssets.h` içine, `Read` yardımcılarının yanına:
   ```cpp
   // "1.1" (H024 schema owner) or a 1.1.x product release written by the installer.
   inline bool ProductVersionAccepted(const std::string& v)
   {
       if (v == "1.1") return true;
       if (v.size() < 5 || v.size() > 8 || v.compare(0, 4, "1.1.") != 0) return false;
       return std::all_of(v.begin() + 4, v.end(), [](unsigned char c) { return c >= '0' && c <= '9'; });
   }
   ```
   (`<algorithm>` gerekirse ekle.)
2. Satır 170'teki birleşik koşulu ayrı denetimlere böl. Her biri başarısız olduğunda **süreç başına bir kez**
   `LOG_WARN("Mochizuki bildirimi reddedildi: {} (bulunan: {})", <koşul adı>, <değer>)` yazar ve `false` döner.
   Koşul adları: `schema`, `release`, `product_version`. Sürüm koşulu
   `!ProductVersionAccepted(manifest.value("product_version", std::string{}))` olur.
3. `VerifyMochi` içindeki diğer başarısızlık dönüşlerine (çalışma DLL'i, model özeti, shader maskesi) de aynı
   biçimde tek seferlik neden satırı ekle. Mantığa dokunma.
4. Testler (`tests/test_mochi_manifest116.py` + C++ birim testi):
   - `ProductVersionAccepted`: kabul `1.1`, `1.1.2`, `1.1.5`, `1.1.6`, `1.1.10`; red `""`, `1.6.4`, `1.10`, `1.1.`,
     `1.1.x`, `1.1.5a`, `1.1.123456`.
   - **Sözleşme testi:** üç kurucu betiğinin bu sürümde yazdığı `product_version` değerleri (betikten okunarak,
     sabit kopyalanmadan) C++ denetiminden geçer. Kurucu ile C++ yeniden ayrışırsa test kırılmalı.
   - RED: 1.1.5 tabanında `"1.1.5"` içeren bildirimle `VerifyMochi` false. GREEN: true.

### A2. XeFG kurulamayınca oyun çöküyor (Company of Heroes 3)

Kanıt (1.1.4, 4 açılışın 4'ü): `XeFG Log: XeFG: Invalid internal state` →
`CreateSwapchain1Internal D3D12InitFromSwapChainDesc error: (4294966296)` →
`CreateSwapChainForHwnd failed: 80070005` → oyun `RelicCoH3.exe+0x5D8680`'de boş işaretçiyle çöküyor. XeFG kurulum
sırasında aynı pencereye kendi iç swapchain'ini açıyor (günlükte `WrappedIDXGISwapChain4 1 created`); hata dalında
bağlam yok edilmediği için pencere dolu kalıyor ve yedek düz swapchain E_ACCESSDENIED alıyor. Upstream OptiScaler da
bu noktada bağlamı yok etmiyor; düzeltme bizim.

1. `OptiScaler/framegen/xefg/XeFG_Dx12.cpp`:
   - `CreateSwapchain1Internal` içinde `D3D12InitFromSwapChainDesc` ve `D3D12GetSwapChainPtr` hata dallarında,
     `ResetPublishedState(); PublishTelemetryFailure(...); return false;` satırlarından **önce**:
     ```cpp
     // A failed init may already own an internal swapchain on hwnd; destroy it so the window is free.
     if (_swapChainContext != nullptr && (!DestroySwapchainContext() || _swapChainContext != nullptr))
         LOG_ERROR("XeFG: half-initialised context could not be destroyed; the fallback swapchain may fail");
     ```
   - Aynısını eski tanımlayıcı yolu `CreateSwapchainInternal` (DXGI_SWAP_CHAIN_DESC, ≈557) için de yap.
   - `_interpolationFailed = true` kalır; aynı oturumda aynı pencere için XeFG yeniden denenmez.
2. Hata sonrası `State::Instance().currentWrappedSwapchain`, `currentSwapchain`, `currentRealSwapchain` ve
   `currentFGSwapchain` yok edilen iç swapchain'i (ya da onun sarmalayıcısını) gösteriyorsa `nullptr` yapılır. Bunu
   `FGHooks::CreateSwapChainForHwnd` (ve `CreateSwapChain`, `CreateSwapChainForCoreWindow`) başarısız dönüş
   yolunda, `scResult == false` iken yap.
3. Kullanıcıya bildir: `ImGui::InsertNotification({ ImGuiToastType::Warning, 20000, "XeFG bu oyunda kurulamadı.\nOyun ara karesiz açıldı. Ayrıntı: OptiScaler.log" })`
   ve günlükte tek satır `XeFG-FALLBACK: ...`. Durum satırı (`LemmylevniStatusLine`) bu durumda "FG: kurulamadı" der.
4. Testler (`tests/test_xefg_fallback116.py`, sahte XeFG proxy + sahte DXGI fabrikası, pencere başına "dolu"
   kaydı tutan):
   - Sahte `D3D12InitFromSwapChainDesc` pencereye iç swapchain açar, sonra −1000 döner. Beklenen: `Destroy` tam bir
     kez çağrılır; pencere kaydı boşalır; `DxgiFactoryHooks` yedek düz swapchain'i **S_OK** ile açar; oyuna geçerli
     bir swapchain döner; `State` işaretçilerinden hiçbiri yok edilen nesneyi göstermez.
   - RED: 1.1.5 tabanında yedek oluşturma 0x80070005 döner.
   - `Destroy` de başarısızsa: hata günlüğü yazılır, çökme yok, yedek yol denenir ve sonucu oyuna aynen döner.
   - Başarılı XeFG kurulumu fixture'larında davranış 1.1.5 ile bayt bayt aynı.

### A3. F5 → FidelityFX otomatik geçişi (E2) geçici olaylarda yanlış tetikleniyor

Kanıt (1.1.5 BO2, 02:13): menüden NR açılınca XeFG ~4 sn hazır değildi ve oyun ~2 sn derinlik vermedi; bu kararlar
"ret" sayıldı ve %30 eşiği oturum boyu FFX'e geçirdi. F5 o ana kadar sağlıklıydı.

1. `OptiScaler/dlssnr/amd/F5AutoFfx.h`:
   - `State`'e ekle: `std::uint32_t settle = 0, windowsOver = 0;`
   - Sabitler: `constexpr std::uint32_t SettleDecisions = 120; constexpr std::uint32_t WindowsRequired = 3;`
   - Yeni: `inline void NoteReset(State& s) { s.settle = SettleDecisions; s.frames = s.rejected = 0; s.windowsOver = 0; }`
     (`ffx`'e dokunmaz.)
   - `Observe` imzası: `Observe(State& s, std::uint32_t percent, std::uint32_t engine, bool counted, bool rejectedNow)`.
     Gövde: `Follow` ve kapalı/sayılmayan kontrollerinden sonra `if (s.settle) { --s.settle; return false; }`;
     `++s.frames; if (rejectedNow) ++s.rejected;` Pencere sonunda:
     ```cpp
     const bool over = std::uint64_t(s.rejected) * 100u >= std::uint64_t(s.frames) * percent;
     s.frames = s.rejected = 0;
     s.windowsOver = over ? s.windowsOver + 1 : 0;
     s.ffx = s.windowsOver >= WindowsRequired;
     return s.ffx;
     ```
2. `PresentExperimental.h` ≈1512 çağrısı:
   ```cpp
   using GS = LegacyGuideSafety::Reason;
   const bool f5Decision = lastGuideSafety.reason == GS::Ready || lastGuideSafety.reason == GS::LowConfidence;
   if(Lemmylevni::F5Auto::Observe(f5Auto, percent, engine,
          useF5 && submissionProven && !stopped && lastFlowValid && !sceneCut && lastDepthReal &&
              lastGuideFrame.boundaryReason==FrameLifecycle::ResetReason::None && f5Decision,
          lastGuideSafety.reason == GS::LowConfidence || lastGuideSafety.confidenceDegraded)) { ...değişmez... }
   ```
   `lastMfgEligible` artık sayaç girdisi değildir (ProducerPending, MissingTextures, ResourceMissing, derinlik yokluğu
   ret sayılmaz).
3. Aynı fonksiyonda `lastReset=lastBridgeReset=FrameLifecycle::TemporalController::ResetHistory(temporalReason);`
   satırının hemen altına: `if (lastReset) Lemmylevni::F5Auto::NoteReset(f5Auto);` NR'nin menüden açılması
   (`NrEnabledReset`) ve sağlayıcı değişimi (`ProviderReinit`) yolları da `NoteReset` çağırır.
4. Menü yardım metni (`##F5AutoFfx114`): "son 240 F5 kararı" yerine "art arda üç 240 kararlık pencerede; sıfırlamadan
   sonraki 120 karar, derinliğin olmadığı ve kılavuzun hazırlanamadığı kararlar sayılmaz".
5. Testler (`tests/test_f5_auto_ffx115.py`'yi güncelle, yeni `..._116.py`):
   - Yalnız `ProducerPending`/`MissingTextures`/derinliksiz kararlarla 10.000 karar → geçiş yok.
   - Gerçek düşük güvenle %50 ret: 1. ve 2. pencere sonunda geçiş yok, 3. pencerenin son kararında `true`.
   - Aradaki bir pencere eşiğin altındaysa sayaç sıfırlanır.
   - Sıfırlamadan sonraki 120 karar sayılmaz.
   - BO2 senaryosu (NR açılışı + 4 sn XeFG hazır değil + 2 sn derinliksiz + sonra sağlıklı F5) → geçiş yok.
   - Kapalı (`percent=0`) eşitlik 1.1.5 ile aynı.

### A4. E5 yeniden: 32-bit DX11 paylaşılan fence

1.1.5'te E5 uygulanıp UBSan "misaligned" bulgusuyla geri alındı. `work/lemmylevni-1.1.5` geçmişindeki E5 commit'ini
bul (mesajı `E5:` ile başlayan, revert'ten önceki) ve `cherry-pick` et. Tek değişiklik `tools/dx9-x86/host.cpp`
`WaitGameFence` içinde:
```cpp
const uint64_t softDeadline = lifecycle->softDeadline; // packed field: copy, never bind a reference
const uint64_t limit = (std::min)(softDeadline, GetTickCount64() + CopyWaitMs);
```
Aynı dosyada packed bir alana `std::min/std::max/std::clamp` ile referans bağlayan başka yer varsa aynı biçimde yerel
kopyaya çevir ve listele. E5'in 1.1.5 testleri (11 madde) UBSan ve ASan ile koşar; menü varsayılanı kapalı kalır.

### A5. 60 saniyelik ölçüm özeti düzeltmeleri (`OptiScaler/telemetry/LemmylevniMeasure.cpp`)

1. ≈121: `MetricText(lastTelemetry.appliedMultiplier)` bilinmiyorsa sonuna `x` eklenmez ("bilinmiyorx" hatası).
2. Oyun FPS: son değer yerine 60 sn penceresinin ortalaması. Ölçüm penceresi boyunca her telemetri örneğinde geçerli
   `gameFps` toplanır; özet "oyun FPS ort X" yazar. Örnek yoksa "bilinmiyor".
3. NR ms: `lastTelemetry.neuralMs` bilinmiyorsa ve pencere içinde DX9 host yolunda `FG-GPU` ölçümü (`PresentExperimental.h`
   ≈1913, `nrMs`) varsa onların ortalaması yazılır ve sonuna "(FG-GPU)" eklenir. Bunun için o satırın ürettiği `nrMs`
   değeri ölçüm modülüne bir toplayıcıyla verilir (günlük metni ayrıştırılmaz).
4. Başlık `"Lemmylevni " + <derleme sürümü> + " ölçüm — "`.
5. C2/E4 ölçüm testlerini güncelle; yeni durumlar: çarpan bilinmiyor, oyun FPS ortalaması (sabit örnek dizisi),
   yalnız FG-GPU kaynağı.

### A6. `[SL_TAG_INVENTORY]` günlük şişmesi (`OptiScaler/hooks/Streamline_Hooks.cpp` ≈505–590)

Black Flag'de 3 dakikada 49 bin satır: `HasResourceMetadataChanged` çift tamponlu kaynaklarda her karede "değişti"
diyor. Kural: (kaynak, tip) başına ilk görülüşte, **biçim veya native/effective boyut** değişince ve en çok 10 sn'de
bir yaz; yalnız işaretçi değişimi yazılmaz. `snapshot` satırları en çok 10 sn'de bir. Test: aynı boyutta iki kaynak
arasında 600 kare gidip gelen fixture → tip başına en çok 2 satır; boyut değişince 1 ek satır.

### A7. DLL aramasının kurucu yedeğine girmesi (`OptiScaler/Util.cpp` `FindFilePath` ≈577)

CoH3 günlüğü: `nvngx_dlss.dll found at …\lemmylevni-h024-history\transaction-…\rollback\OptiScaler\streamline\…`.
`isDanielData` yanına bir dışlama yardımcı fonksiyonu ekle: yolun herhangi bir bileşeni (büyük/küçük harf duyarsız)
`lemmylevni-h024-history` ise aday reddedilir; BFS bu klasöre hiç inmez. Test: geçici klasör ağacında dosya yalnız
yedek klasörde → `nullopt`; hem yedekte hem `OptiScaler\streamline`'da → streamline yolu.

### A8. Mochizuki bellek yetmezliği sessiz kalıyor

`MochizukiNrRuntime.cpp` ≈3140–3160 kabul edilmeyen bellek kararında `why` metnini üretiyor ama NR sessizce duruyor
(CoH3: "insufficient VRAM for 2560x1440 (need 2440 MB, free 0 MB …)"). Bu metin NR menüsündeki durum satırına ve FPS
katmanındaki Lemmylevni durum satırına ulaşmalı: "Mochizuki: ekran kartı belleği yetmedi (gereken X MB, boş Y MB).
NR şu an çalışmıyor; bellek boşalınca yeniden denenir." Yeniden deneme mantığı değişmez. Bu metnin hangi yoldan
(`mochizuki->Status()` → `observationDetail` → menü) aktığını bul; kopuksa bağla. Test: sahte bellek kararı
`Reject` → menü durum sağlayıcısı bu metni döner; `Admit` sonrası metin temizlenir.

### A9. NR derleme önbelleği güncellemeden sonra kayboluyor

Kanıt: BO2 1.1.4 → 1.1.5 güncellemesinden sonra ilk açılışta NR ~50 sn, Black Flag'de 73 sn, CoH3 ilk kurulumda 58 sn
derlendi (`ACO binary …: cache miss`); sonraki açılışlar ~2 sn.
1. Önbellek anahtarının neyden oluştuğunu ve dosyaların nerede tutulduğunu bul (`dlssnr-amd\aco`, pipeline önbelleği,
   `%LOCALAPPDATA%`). Raporla.
2. Anahtar, kernel girdisi (SPIR-V/şablon) ve sürücü kimliği aynı kaldığı hâlde yalnız çalışma DLL'inin özeti
   yüzünden değişiyorsa: anahtardan DLL özetini çıkar, kernel girdisinin özeti ve sürücü sürümü kalsın.
3. Kurucu güncellemede önbellek klasörünü siliyor ya da yedeğe taşıyorsa korusun (kaldırmada silinir).
4. Test: aynı kernel + aynı sürücü, farklı DLL özeti → hit; farklı sürücü → miss; kurucu güncelleme senaryosunda
   önbellek dosyaları yerinde. Kök neden bunlardan hiçbiri değilse kod değiştirme, bulguyu raporla.

---

## B. Upstream'den uyarlanan stabilite düzeltmeleri

### B1. ANR (nvngx FG değiştiricisi) ile oyundan çıkarken çökme

Kaynak: `optiscaler/OptiScaler@5e01ef48` ("Prevent a crash on exit when using Nvngx FG replacements"). Bizde yok.
`OptiScaler/framegen/nvngx/Nvngx_FG.cpp`:
1. Dosya başına (gerekirse `proxies/KernelBase_Proxy.h` include):
   ```cpp
   // During process exit Streamline's DLL_PROCESS_DETACH releases its features and shuts NGX down. Replacement DLLs
   // (ANR) are loaded after sl.dlss_g, so the loader has already detached them and their globals are freed.
   static bool IsProcessExiting()
   {
       using PFN_RtlDllShutdownInProgress = BOOLEAN(NTAPI*)();
       static auto rtlDllShutdownInProgress = (PFN_RtlDllShutdownInProgress) KernelBaseProxy::GetProcAddress_()(
           KernelBaseProxy::GetModuleHandleW_()(L"ntdll.dll"), "RtlDllShutdownInProgress");
       return State::Instance().isShuttingDown ||
              (rtlDllShutdownInProgress != nullptr && rtlDllShutdownInProgress() != FALSE);
   }
   ```
2. `if (!provider) return NVSDK_NGX_Result_Fail;` kontrolünden sonra, sağlayıcıya çağrı yapılmadan önce
   `if (IsProcessExiting()) return NVSDK_NGX_Result_Success;` ekle: `D3D12_Shutdown`, `D3D12_Shutdown1`,
   `VULKAN_Shutdown`, `VULKAN_Shutdown1`.
3. `D3D12_ReleaseFeature` ve `VULKAN_ReleaseFeature` başında, kilit alınmadan ve tanıtıcı silinmeden önce aynı erken
   dönüş (tanıtıcı süreç kapanışına bırakılır).
4. `D3D12_ValidateDanielShutdown` ve diğer fonksiyonlara dokunma.
5. Test: `IsProcessExiting` sahte olarak true iken altı fonksiyonda sağlayıcıya çağrı yok ve sonuç Success; false
   iken çağrılar 1.1.5 ile aynı.

### B2. Swapchain değiştirilmiş ayarla kurulamazsa oyunun kendi ayarıyla bir kez daha dene

Kaynak: janblade F5 `2be5119d` (commit gövdesindeki "Hunks adapted" listesi), F5'in uyarladığı upstream mantığı.
Bizim dosyalar: `OptiScaler/hooks/DxgiFactory_Hooks.cpp`, `DxgiFactory_WrappedCalls.cpp`.
- Bütün düz yedek oluşturma noktalarında (CreateSwapChain, ForHwnd, ForCoreWindow, DLSSG ikizleri, WrappedCalls
  karşılıkları): `localDesc`/`localFullscreenDesc` ile oluşturma başarısız olursa **ve** oyunun tanımlayıcısından
  farklıysa (`memcmp`), aynı pencere için oyunun kendi `*pDesc`/`*pFullscreenDesc`'i ile **bir kez** daha dene.
  Başarılı olursa `SCAllowTearing`, `SCLastFlags`, `realExclusiveFullscreen` oyunun tanımlayıcısından kaydedilir.
- XeFG'nin zorladığı pencereli mod bu "değiştirilmiş" tanımlayıcının parçasıdır; yeniden deneme onu düşürür.
- F5'teki `SdrToHdr` / HDR planı ve "tearing-aware Prepare…" yardımcıları bizde yoksa o parçaları atla ve listele.
- Sıra A2 ile: önce A2 (XeFG bağlamı yok edildi), sonra düz oluşturma, o da olmazsa bu yeniden deneme.
- Test: sahte fabrika değiştirilmiş tanımlayıcıyı reddeder, oyununkini kabul eder → S_OK, tek yeniden deneme;
  ikisi de reddedilir → oyunun hatası aynen döner; tanımlayıcılar aynıysa yeniden deneme yok.

### B3. Tutulan FG swapchain'i: başarısız kurulumda bırak ve yeniden dene

Kaynak: janblade F5 `69db48b4` (gövdedeki liste). Bizim dosyalar: `hooks/FG_Hooks.cpp/.h`, `DxgiFactory_Hooks.cpp`,
`DxgiFactory_WrappedCalls.cpp`.
- `FGPreserveSwapChain` ile oyunun son `Release`'inde tutulan FG swapchain'i hatırlanır (FG kütüphanesinin kendi
  referans sayısıyla). Yalnız XeFG ve FSR FG için.
- Her DXGI CreateSwapChain* kancası FG swapchain'i oluşturmadan önce: tutulan swapchain başka pencere ya da kuyruk
  içinse bırakılır.
- Tutulan swapchain'in yeniden kullanımıyla FG oluşturma başarısız olursa tutulan bırakılır ve **bir kez** daha
  denenir.
- İç içe FG resize'larının kilitlenmesi (ResizeScope, tek seferlik mutex) parçası da uyarlanır.
- Bizde korunacaklar: REFramework uyumu (yalnız kendi referanslarımız), pencereli/HDR tutma kuralı, Daniel
  swapchain bağlaması (`DanielSwapchainInterop`).
- Test: başka pencere için oluşturma → tutulan bırakılır; tutulanla başarısız oluşturma → bırak + tek yeniden deneme;
  iç içe resize fixture'ında kilitlenme yok (zaman aşımlı test).

### B4. D3D12 cihaz oluşturma ile GPU algılama yarışı

Kaynak: janblade F5 `fdab85b4` = `optiscaler/OptiScaler@e5898939`. Bizde `probeDeviceMutex` yok. CoH3 ve Black Flag
açılışında art arda 9070 XT → dahili grafik → 9070 XT cihazları oluşturuluyor.
- `misc/IdentifyGpu.h`: `std::recursive_mutex probeDeviceMutex` (public).
- `IdentifyGpu.cpp` `updateD3d12Capabilities`: algılama sondası kilidi yerel cihaz oluşturulmadan önce alır, son
  `Release`'e kadar tutar.
- `hooks/D3D12_Hooks.cpp` `hkD3D12CreateDevice` ve `hkCreateDevice`: özgün oluşturma çağrısının çevresinde kilit.
  Daniel host çağıran yolu (`DanielRuntime::IsHostCaller`) da kilitlenir. `ppDevice == nullptr` erken dönüşü kilitsiz.
  Oluşturmadan sonraki kodumuz değişmez.
- Test: iki iş parçacığı (sonda + oyun oluşturması) → sonda kilit tutarken oyun oluşturması bekler; özyinelemeli
  çağrıda kilitlenme yok.

### B5. NGX yazılım cihazı / özelliğin komut listesinin cihazında oluşturulması

Kaynak: janblade F5 `2b9f7b7c` = `optiscaler/OptiScaler@c3b6009f`. Bizde `IsSoftwareDevice` yok.
- `NVSDK_NGX_D3D12_Init_Ext`: oyunun gerçek cihazı başlatıldıktan sonra gelen yazılım cihazı (WARP, adaptör satıcısı
  Microsoft; LUID `IdentifyGpu`'dan) yok sayılır, Success döner, mevcut cihaz korunur.
- `EnsureD3D12Device`: komut listesinin cihazını sorar; Init cihazından farklıysa onu kullanır (sahiplenmeden),
  uyarı yazar.
- NR yolunun cihaz seçimine dokunma (F5 de dokunmadı); commit gövdesindeki "Which device Neural Rendering uses"
  notunu bizim için de doğrula ve raporla.
- Test: WARP Init sonrası cihaz değişmez; farklı cihazlı komut listesi → özellik o cihazda.

---

## C. wilsjo2 v0.10.0'dan

### C1. NR yükselticiden sonra çalışırken hareket vektörü ölçeği (denetim + gerekirse düzeltme)

Kaynak: wilsjo2 `256b5551` ("Own pass host after the upscaler: motion vectors scaled to the model's picture";
`NrHost_Vk.cpp`'de `pass.mvScaleX = frame.mvScaleX * float(frame.size.width) / float(region.width)`). Onların ana
makinesi bizde yok; kural bizim yollarımızda denetlenir.
- NR'nin yükseltici sonrasında çalıştığı her yol: Mochizuki "Çalışma yeri = Yükseltici sonrası" (`NRHookPoint=0`),
  `[DlssNr] RunBeforeSR=false`, Daniel'in yükseltici sonrası yolu. Modele giden hareket, modelin gördüğü görüntünün
  pikseli cinsinden olmalı: oyunun vektörleri işleme boyutundaysa (MVLowRes / DisplayResolutionMVs kapalı) ölçek
  `çıkış / işleme` ile çarpılır; çıkış boyutundaysa çarpılmaz; çift ölçekleme olmaz.
- Test fixture'ı: işleme 1536x864, çıkış 2560x1440, işleme boyutunda +12 px yatay vektör → model +20 px görür;
  çıkış boyutunda +20 px vektör → +20 px. Her yol için ayrı.
- Test 1.1.5'te geçiyorsa kod değiştirme; rapora "zaten doğru" yaz. Kırılıyorsa düzelt.

### C2. Kalibratör (varsayılan kapalı, yalnız elle başlatılır)

Kaynak: wilsjo2 `v0.10.1` `OptiScaler/dlssnr/DlssNr_Calibrate.cpp`, `NrCalibrate.h`, `tests/nr_calibrate/`.
Kalibratör tutulan bir karede ten maskesini okur ve ten, ortam ve parlak bölge korumalarını
(`DlssNrSkinDetail`, `SkinColour`, `EnvironmentDetail`, `EnvironmentColour`, `MaxRatio`, `TransferStrength`,
`ColourStrength`) seçilen hedefe göre ayarlar. Bu ayarlar bizde `Config` ve `shaders/dlssnr/DlssNr_Dx12.cpp`
resolve parametrelerinde var.
1. **Önce kapı testi:** bu yedi ayarın kullanıcının yollarında (AMD köprüsü üzerinden Mochizuki ve Daniel,
   `dlssnr/amd/PresentExperimental.h`) çıktıyı gerçekten etkileyip etkilemediğini bir fixture ile göster. Etkilemiyorsa
   C2'yi **YAPILMADI — kullanıcı yolunda etkisiz** diye raporla ve kod yazma.
2. Etkiliyorsa: uyarla (kopyalama), menüde NR sayfasına "Ten ve ortam ayarlarını kalibre et (deneysel)" düğmesi.
   Asla kendiliğinden çalışmaz. Sonuç önce gösterilir ("Uygula" / "Vazgeç"); "Vazgeç" bütün değerleri geri koyar.
   Uygulanınca yalnız o oyunun INI'sine yazılır.
3. wilsjo2'nin INT8/NVFP4/FP8 "2xPass-in-one / Alternate training" modelleri, kendi Vulkan ana makinesi
   (`NrHost_Vk`, `NrFp8_Vk`) ve menü yeniden tasarımı **alınmaz**.
4. Testler: onların `CalibrateTests` mantığı bizim fixture'la; kapalı eşitlik (düğmeye basılmazsa hiçbir değer
   değişmez); "Vazgeç" sonrası değerler bayt bayt aynı.

---

## F. F5 hareket hesabı iyileştirmeleri (janblade F5 v0.1.40)

Bizim F5 entegrasyonu `legacy_motion/` (F5 revizyonu `4d72d53e`, OpticalFlow/SceneCut/TrustMask) ve
`dlssnr/amd/F5LegacyFlow.*`, `F5GuideCopy.h`, `PresentExperimental.h`. F5'in çekirdek GPU dosyaları
(`OptiScaler/motion/*`) o revizyondan beri değişmedi; değişen, akışın NR ve FG'ye nasıl verildiği. Aşağıdaki kurallar
bizim kodda uygulanır.

### F1. Akış olmayan tek bir sunum NR geçmişini sıfırlamaz

Kaynak: F5 `07add0ed`. Bizde `flowValid=false` iken `f.motion=nullptr` (≈2162). Kural: NR geçmişi yalnız şunlarla
sıfırlanır: ayar/motor değişimi, kaynak değişimi, üreticinin kendi sıfırlaması (sahne kesimi, kuyruk değişimi),
boyut/model değişimi. Tek tek akışsız sunumlar sıfırlamaz. Test: akış, akışsız, akış, akışsız… 600 kare →
`InvalidateNeuralHistory` 0 kez (ilk kurulum hariç); 2 sn'den uzun akışsız aralık → üretici sıfırlaması bir kez.
RED/GREEN gerekmez; 1.1.5'te zaten geçiyorsa "zaten doğru" yaz.

### F2. Üreticinin sıfırlaması bekleyen olarak kalır

Kaynak: F5 `db617fe0` (S2). F5'in sahne kesimi ya da kuyruk değişimi sıfırlaması, o sunum NR'ye ulaşmadıysa (NR
meşgul, yedek yol, foveation reddi) kaybolmaz; akışı alan ilk sunumda uygulanır ve sonra temizlenir. Test: kesim
karesinde NR reddi → sonraki kabul edilen karede `reset=true` bir kez.

### F3. Oyunun kendi yükselticisi varken F5'e oyunun derinliği (varsayılan kapalı)

Kaynak: F5 `49aeaf5a`. Oyun bir yükseltici çağırırken bizim sahne derinliği bulucusu bekliyor; F5 akışı derinliksiz
çalışıyor ve karakter kenarlarında hareket karışıyor.
- Yeni ayar `[DlssNr] F5UpscalerDepth = false` (`Config.h/.cpp` okuma/yazma), menüde F5 bloğunda
  "F5: oyunun yükseltici derinliğini kullan (deneysel)".
- Açıkken: aynı sunum için yükseltici girdisinden gelen derinlik (sunum kuyruğunda gönderilmiş, görüntü boyutunda ya
  da işleme alt dikdörtgeniyle) F5'e verilir. Derinlik-şablon biçimleri (D32S8, D24S8, D32, D16) yakalamada kendi
  typeless kopyasını alır. İşleme alt dikdörtgeni görüntüye yerleştirilir (F5 `DepthTransformForRect`); dinamik
  çözünürlükte güven maskesi sıfırlanmaz. Referans F5 listesi çalışana kadar tutulur. `COPY_DEST`'teki kopya liste
  için shader-resource durumuna alınıp geri döndürülür.
- Günlük: derinlik alınınca / kaybolunca tek satır, 600 kaçırmada bir neden satırı.
- Testler: kapalı eşitlik (F5 girdileri ve imzası 1.1.5 ile aynı); alt dikdörtgen dönüşümü; D24S8 kopyası; durum
  geçişleri D3D12 hata katmanında 0 hata (WARP varsa).

### F4. Akışın doğru sunumla eşlenmesi (denetim)

Kaynak: F5 `2f57ed97`, `db617fe0` (S1). F5'te akış `State::frameCount` ile eşlendiği için yarış vardı; tek seferlik
belirteç + kuyruk + görüntü + boyut ile değiştirildi. Bizde `frameCount` kullanılmıyor, `CurrentFrameIdentity()` /
kaynak kimliği var. Denetle: bir akış yalnız aynı kuyruk, aynı renk kaynağı ve aynı boyuttaki sunuma verilir ve bir
kez tüketilir. Test geçiyorsa "zaten doğru"; geçmiyorsa bu kurala göre düzelt.

Alınmaz: F5'in NVIDIA FG çıkışı, `MotionSource=optical` ile oyunun kendi FG'sine akış verme, F5Low DLSS-G yolu,
FPS katmanı satırları, F5LUT resim ayarları, OptiSharpen, OpenRR (sonraki sürümlere).

---

## D. Derleme ve paket

- 1.1.5'teki D bölümü aynen: temiz derleme, sahipli ikililerin SHA-256'ları, kurucu matrisi, paket karşılaştırması
  (1.1.5'e göre aynı / değişen / eklenen / silinen), `Ekler/` değişmez.
- Yeni INI anahtarları ve varsayılanları: `[DlssNr] F5UpscalerDepth=false`. Kullanıcının var olan değerleri korunur.
- Kurucu `product_version` olarak `1.1.6` yazar; A1 sözleşme testi pakette de koşar.
- Release `lemmylevni-1.1.6`, prerelease, başlık `Lemmylevni 1.1.6`. Ek dosyalar 1.1.5 ile aynı düzende.
- `1.1.6-OKU.md`:
  - Kaynak dalı: `kaynak/1.1.6` (Claude açacak; sen yazma ama OKU'da bu adı kullan).
  - "Paket NVIDIA'nın `nvngx_dlssnr.dll` dosyasını ve Daniel'in kurucusunu içerir; herkese açık paylaşılmaz."
  - Madde tablosu (TAMAM / YAPILMADI / GERİ ALINDI), yeni ayarın menü yeri.
  - Test sırası: (1) CoH3 varsayılan ayarlarla açılıyor mu (XeFG kurulamazsa ara karesiz açılmalı ve uyarı çıkmalı);
    (2) herhangi bir oyunda menüden Daniel → Mochizuki → Daniel geçişi, oyunu kapatıp açınca yine geçilebiliyor mu;
    (3) ANR açıkken oyundan çıkış; (4) BO2'de F5 + "F5 çok reddederse FidelityFX'e geç" açık, NR'yi menüden kapatıp
    aç: geçiş olmamalı; (5) güncelleme sonrası ilk açılışta NR'nin ne kadar sürede geldiği.
    Çevrimiçi ve hile korumalı modlarda deneme.

## Rapor

- Her madde: TAMAM / YAPILMADI / GERİ ALINDI / ZATEN DOĞRUYDU + bir cümle + RED/GREEN/eşitlik test sayıları.
- B ve F maddeleri için alınan / atlanan parçalar listesi ve `Ported-from` satırları.
- A9 ve C2 kapı testinin bulgusu.
- Windows, GPU ve oyun testi yapılmadı. Hiçbir madde için "oyunda çalışıyor" deme.
