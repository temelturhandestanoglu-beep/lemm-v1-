# Daniel MFG: exact pre.1 incelemesi ve sınırlı aşama teşhisi

## Sonuç sınırı

Kullanıcının Daniel MFG denemesinde neden başlayamadığını bilmiyorum. Sağlanan son OptiScaler oturumu ANR FG + Daniel NR çalıştırıyor; başarısız bir Daniel public Init/Create/Evaluate dönüşünü içermiyor. Bu çalışma Daniel MFG arızasının giderildiği iddiasını taşımaz. Kanıtlanan değişiklik, hangi başlatma/public API aşamasına ulaşıldığını ve hangi yerel kapının çağrıyı reddettiğini sınırlı kayıtlarla ayırır.

Kaynak tabanı `b3327ed3adf1a177d1e7f2fe4b363a048979b1f5` (2.3.8.1). Host, bu sürümün sağlanan NR-Dahil arşivinin içindeki `NeuralHub_v0.10.0-pre.1.zip` → NSIS setup → manager → gömülü LZMS payload zincirinden çıkarıldı. Host SHA-256:

`2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89`

Boyut: 15,724,544 bayt. Image base: `0x180000000`. Aşağıdaki adresler RVA'dır. DLL çalıştırılmadı; GPU veya oyun deneyi yapılmadı. `inspection.json` dosya kimliğini ve kayıtlı disassembly parçalarının hashlerini taşır.

## Oturumlar birbirine karıştırılmadı

- `OptiScaler(20261125-175712).log`: PID 21996; 20:55:27–20:56:53. Başlangıç satırları 16–19 FG replacement olarak `Apex Neural Rendering FG`, satır 30 NR backend olarak `daniel` gösterir. Final INI aynı seçimleri içerir. Logdaki 1,199 satırda `Daniel MFG` public provider dönüşü yoktur.
- Aynı oturumda ANR DLL yüklemesi satır 209, native Create satır 531/586, başarılı replacement Evaluate satır 605 ile gözlenir. `RTXMFG` wrapper sayaçlarının sıfır olması bu çağrıları geçersiz kılmaz; wrapper bu yolu gözlemlemiyor.
- `.previous(7).log`, ayrı PID 6980'dır. Bu oturum için eşleşen OptiScaler başlangıç kaydı yoktur; FG motorunu tanımlamaz.
- `.previous2(5).log`, önceki PID 7376 dosyasının byte-for-byte kopyasıdır. Yeni bir Daniel denemesi olarak sayılmadı.

Bu kapsam kullanıcının yanlış seçim yaptığını göstermez. Geçmiş bir Daniel denemesinin başarısızlığını da çürütmez.

## Exact pre.1 hostun başlangıç sözleşmesi

| Kanıt | Exact pre.1 adresi | İmplikasyon |
|---|---|---|
| Public Create trampoline | `0x35170 → 0x30360` | Public NGX Create core dispatcher'a gider. |
| Public Evaluate trampoline | `0x351a0 → 0x31a50` | Public Evaluate ayrı dispatcher'dır. |
| Create warm-up helper | `0x6c7e0` | İlk Present öncesi Create tanınmış bir durumdur. |
| Compute gate ve açıklama | `0x6c837–0x6c898` | `[0xef8af8] <= 0` ise warm-up, ilk Present/ilk Evaluate açıklamasını kaydedip döner; tek başına Create sırası hata kanıtı değildir. |
| Gerçek FG Evaluate compute gate | `0x6d3b0–0x6d3b8` | Aynı compute-state pozitif değilse hata dalına gider. HostStart başarıyla aynı şey değildir. |
| FG pre-Present callback | `0x5d5a0`, hazırlık çağrısı `0x5fa21` | Typed swapchain/frontend ve bir defalık hazırlık kontrollerinden sonra compute-open `0x90de0` çağrılır. |
| Compute-open | `0x90de0`; success yazımı `0x90f0a` | Gerçek device/frontend hazırlığı başarıyla açılırsa compute-state `1` olur. |
| FG hazırlığı tamamlandı/başarılı | `0x5fae2`, `0x5fb12` | Başarı sonucu `[0xee7051]`, tamamlanma `[0xee7050]` içinde ayrıdır. Tamamlanmış başarısız hazırlık, başarı değildir. |
| İlk Present öncesi availability | `0x6c250`, kayıt `0x6c3d2` | İlk capability sorgusunun Present öncesinde olması host tarafından öngörülür. |

`create-warmup.asm`, `evaluate-compute-gate.asm`, `present-startup.asm`, `compute-open.asm` ve `availability-before-present.asm` bu bölgelerin dar dökümleridir. `fg-*-xrefs.json`, metin/veri/doğrudan çağrı referanslarını saklar. Bunlar bütün programdaki olası dolaylı çağrıların yokluk kanıtı değildir.

İncelenen export listesinde public `modelReady`/FG-ready sorgusu yoktur; `NeuralHub_HostAbi`, `NeuralHub_HostVersion`, `NeuralHub_HostStart` vardır. Private RVA'lar üretim koduna eklenmedi, host belleği okunmadı/yazılmadı ve bağımsız bir başarı bayrağı uydurulmadı.

### Olası mekanizma, henüz olay kanıtı değil

İlk gerçek FG Evaluate compute hazırlığından önce çağrılırsa host hata döndürebilir. Mevcut `DanielEvaluationHealth` gerçek native Evaluate hatasını süreç boyunca terminal kabul eder. Bu iki davranış statik kaynakta görülür; sağlanan oturum kayıtları böyle bir Daniel sırası göstermiyor. İlk hatayı başarı gibi göstermek, kör tekrar eklemek veya capability kapısını gevşetmek için kanıt yoktur. Bunların hiçbiri yapılmadı.

## Canlı seçim ve açılış seçimi

`DanielRuntime::CaptureLaunchFg` açılış FG seçimini yakalar; `Requested()` aynı süreç için bunu korur. NR-only host açıldıktan sonra menüde Daniel FG seçmek sonraki açılış içindir.

Bu davranış b332 menüsünde zaten açıklanmıştır:

- `HostFgSwitch::Supported` ve `CanApply`, Daniel'i canlı ANR/XeFG geçişinden dışlar.
- `SaveSelection`, aktif motor kimliğini değiştirmeden yeniden başlatma seçimini kaydeder.
- `menu_common.cpp` çalışan motoru ancak `fg->IsActive() && !fg->IsPaused()` durumunda yazar. Farklı bekleyen seçim için `Seçili (oyun yeniden başlatılınca)` gösterir.
- Daniel düğmesinin tooltip'i giriş ve çıkışın yeniden başlatma gerektirdiğini söyler; seçili/aktif Daniel için kalıcı yeniden başlatma uyarısı da vardır.

Dolayısıyla `requested_fg=0`, daha sonra menüde seçilmiş Daniel isteğini kendiliğinden uygulamaz. Bu tek başına açılış hatası değildir. Yeni teşhis kaydı bu ayrımı görünür kılar.

## Değişen teşhis davranışı

`DanielRuntime.cpp`:

- Discovery: süreç başlangıcında yakalanan `requested_nr`, `requested_fg`.
- Assets: hangi slotun kontrol edildiği, doğrulama sonucu, carrier ve etkinleştirilecek slotlar.
- HostLoad ve HostBootstrap giriş/çıkışı. Girişin olup çıkışın olmaması host çağrısının tamamlanmadığını ayırabilir.
- Başarısız Windows host yüklemesinin hata kodu logdan önce saklanır; logger'ın kendi API çağrıları asıl hata kodunu değiştiremez.
- HostReady: ayrı `nr_ready`, `fg_ready`; `model_gpu=unobserved` ifadesi bootstrap ile gerçek model çalışmasını ayırır.

`Nvngx_Daniel` / `DanielNgxBridge` / `DanielProviderSession`:

- Eksik core NGX exportunun adı.
- Gerçek native Init, capability query ve capability cleanup çağrılarının giriş/çıkışları.
- Init, query, cleanup ve birleşik sonuç; parametre nesnesinin dönüp dönmediği; gözlenen Available ve MaxGenerated alanları. Gözlenmeyen kapasite `unknown` kalır.
- Cleanup başarısız olsa da daha önce okunmuş alanlar yalnız tanı için korunur. Kullanılabilir kapasiteye dönüşmezler; capability yayımı aynı kapılardan geçer.
- Create/Evaluate/Requirements için ilk iki provider çağrısının giriş/çıkışı ve çağrının native hosta ulaşıp ulaşmadığı.
- Aşama başına en çok sekiz durum değişimi: runtime/FG slot bekleme, session hazır olmaması, yerel GPU sıralama reddi, native sonuç, terminal Evaluate durumu.
- Sürekli değişen yerel Evaluate hataları eski sonuç kaydını da sınırsız büyütmez. Tanı bütçesi dolmuş olsa bile ilk gerçek native Evaluate hatası ayrıca görünür kalır; mevcut terminal kapı bu kaydı tek seferle sınırlar.

API dönüşleri, pending Init ömrü, device/feature sahipliği, modeli başlatan kapılar, kalite, çözünürlük, pass ayarları ve native başarısızlıktan sonra yeniden deneme politikası değiştirilmedi.

## Regresyon kanıtı

| Test | Önce | Sonra |
|---|---|---|
| `test_daniel_game_flow.py` | Eski 22 senaryo geçti; yeni ilk 9 teşhis senaryosu beklenen eksik kayıt nedeniyle başarısız oldu. | 32/32; ASan/UBSan. |
| Değişken yerel Evaluate hata baskısı | Yeni `diagnostic-churn-bounded`, sınırsız eski log nedeniyle başarısız oldu. | 4,000 yerel hata native Evaluate'e girmiyor, health'i bozmuyor, log bütçesi içinde kalıyor; sonraki ilk gerçek native hata görünür. |
| `test_daniel_bootstrap.py` | Yeni 3 senaryo HostStart giriş/çıkış kaydı yokluğundan başarısız oldu. | 81/81; ASan/UBSan. |
| Bağımsız review: Win32 last-error korunması | Loader 126 verirken logger'ın TLS last-error değerini 1234 yapması, eski hata mesajını bozdu ve yeni test kırmızı oldu. | Yükleyici dönüşünün hemen ardından snapshot alınır; status 126'yı korur. |

`diagnostics-red/results.json`, `churn-red/results.json`, `bootstrap-red/results.json` ve `load-error-red/results.json` kırmızı aşamayı; `diagnostics-final/results.json` ve `bootstrap-final/results.json` son yeşil aşamayı saklar. `bootstrap-green/results.json`, review düzeltmesinden önceki 80 senaryoluk ara kontroldür.

Testler gerçek provider/header/session/bridge/runtime kodunu derler. Win32 yükleyici, host exportları, COM/GPU nesneleri ve gerçek vendor yürütmesi sınırında fakes vardır. Native çağrı giriş/çıkış sırası, sahte dış hostun gerçek üretim sınıflarına yapılan çağrılarıyla gözlenir; kaynak metni eşleştirmesi bir davranış testi yerine kullanılmaz. Bu sonuçlar Windows oyununda başarılı Daniel MFG/GPU çıktısı veya fiziksel ekranda gösterilmiş ek kare kanıtı değildir.

Yeniden çalıştırma:

```sh
python tests/test_daniel_game_flow.py --out /tmp/daniel-provider-check
python tests/test_daniel_bootstrap.py --out /tmp/daniel-bootstrap-check
git diff --check -- OptiScaler/framegen/nvngx tests
```

Statik kanıtın bir örneğini aynı hashli hosttan yeniden üretme:

```sh
objdump -d -M intel --no-show-raw-insn \
  --start-address=0x18006c7e0 --stop-address=0x18006cae1 neuralhub_host.dll
```
