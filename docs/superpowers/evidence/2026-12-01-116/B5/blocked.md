# B5 — NGX yazılım cihazı ve komut listesinin cihazı

**Durum YAPILMADI.** B5'in WARP koruması, NGX'in sakladığı D3D12 cihazının son `Release` bildirimine bağlı. 1.1.5 ve kabul edilmiş B4 ağacında bu bildirim ve aynı cihazı yeniden başlatırken kullanılan sıfırlama zinciri bulunamadı. İş emrindeki eksik kaynak yapısında maddeyi durdurma kuralı uygulandı. Üretim dosyası, test dosyası, uygulama denemesi, hedefli RED, hedefli GREEN ve hedefli davranış eşitliği testi sayılarının her biri **0**.

## Kaynak ve engel

Kabul edilmiş başlangıç `190da77c98ccf68ce7975b4e9fd9657db5629dfa`, ağaç `e4effcda257e05248d43c759779ef816cda2f561`. Sabit 1.1.5 `b885f390ef6a8266ad364555c2e809855eb46ef7`, ağaç `b937e4c86efee330409c3d29990e09e9afa860a1`. Aşağıdaki yollar `OptiScaler/` altında. Upstream satırları adı verilen revizyona ait.

| Kaynak | Satır ve bulgu |
| --- | --- |
| Yerel `inputs/NVNGX_DLSS_Dx12.cpp` | 109'da dosyaya özel cihaz işaretçisi. `Init_Ext` 277–286'da adres eşitliğinde Success döner. 297–303'te referans almadan gelen işaretçiyi, ayrı `currentD3D12Device` alanını ve `nvngxDx12Inited` durumunu ayarlar. 527–529'da normal NGX kapanışı yerel durumu temizler. |
| Yerel `hooks/D3D12_Hooks.cpp`, `State.h`, `inputs/NVNGX_DLSS.h` | Release hook 2650–2680'de Intel için ayrı bir yol izler. Diğer durumda yalnız eşleşen güncel cihaz için sayacı yoklar ve 2666–2675'te `currentD3D12Device` alanını temizler. Son Release sonucunu 2678–2679'da döndürür. Bu akış NGX'e cihaz ölümü bildirmez. Cihaz vektörüne 2380 ve 2525'te ekleme yapılır, tanım `State.h:481`'dedir. `HookToDevice` 3066–3082'de sampler hook zaten kuruluysa cihazın Release hedefini işlemeden döner. NGX başlığında 1–20 arasında cihaz ölümü bildirimi tanımı yok. |
| F5 parent `b93c6ef3935728e8f87ea877812db885b3669eeb` | `inputs/NVNGX_DLSS_Dx12.cpp:47–49,219,238–243,394–398` işaretçiyle birlikte tutulan atomik durumu, aynı adresin yeniden kullanılmasına karşı Init denetimini, kabul edilen Init'teki sıfırlamayı ve eşleşen cihaz için ölüm bildirimini gösterir. `inputs/NVNGX_DLSS.h:3` bildirimi tanımlar. `hooks/D3D12_Hooks.cpp:1739–1768` güncel veya kayıtlı cihazın son referansında `NVNGXDx12DeviceDestroyed(device)` çağırır. Farklı Release hedefleri için hook kurulumu 1781–1816 ve 2436–2453'te, kilitli cihaz kaydı `State.h:468–499,528–529`'dadır. |
| OptiScaler parent `8a72f5cfdf22e404015ca6c5f512224438125343` | `inputs/NVNGX_DLSS_Dx12.cpp:30–33,200,215–220,371–375` aynı NGX durum ve sıfırlama protokolünü, `inputs/NVNGX_DLSS.h:3` bildirimi gösterir. `hooks/D3D12_Hooks.cpp:1711–1719` özgün Release sonucu sıfırsa cihazı kayıttan çıkarır ve NGX'e bildirir. |
| B5 kaynak değişiklikleri | Her iki commit yalnız `inputs/NVNGX_DLSS_Dx12.cpp` dosyasına dokunur. F5'te 49–62 yeni LUID/Microsoft yardımcı fonksiyonu, 240–245 WARP reddi, 706–732 geçici COM referansını bırakma, yeni cihazı seçme ve seçimde durumu sıfırlama. OptiScaler karşılıkları 32–45, 221–227 ve 657–683. |

NGX cihazı son referansını kaybeder ve uygulama NGX Shutdown çağırmazsa yerelde NGX işaretçisi ve `nvngxDx12Inited` değeri kayıtlı kalabilir. Sonraki WARP Init'i yalnız bu iki alanla elemek, o işaretçiyi korur. Upstream'de ölüm bildirimi nedeniyle WARP koruması o durumda devreye girmez. `currentD3D12Device` başka bir cihazı gösterebildiği için NGX'in önceden tuttuğu cihazın canlılığı bu alandan çıkarılamaz. Yeni `IsSoftwareDevice` fonksiyonu B5 kapsamındadır ve yokluğu engel sayılmadı. Engeli oluşturan mevcut yapı, NGX cihaz kimliğine bağlı gerçek son-Release bildirimi ile Init ve cihaz seçimi sırasında kullanılan sıfırlama protokolüdür. Yapay bir yaşam durumu, geniş yaşam döngüsü portu veya kısmi B5 yaması uygulanmadı.

Yerel `EnsureD3D12Device` (804–818) dolu işaretçiyle cihaz sorgulamadan döner. Boş işaretçide `GetDevice` referansını bırakmaz. `TryCreateOptiFeature` 835 ve 895'te bu yardımcıyı çağırır, 925'te `feature->Init` çağrısına saklanan cihazı verir. Başarılı komut listesi sorgusu ve geçici referans dengesi dar kapsamda uygulanabilir olsa da B5'in tamamı durduruldu. Yerel doğrudan native passthrough (999–1007) ve F5 B5 ağacındaki karşılığı (891–899) `EnsureD3D12Device` çağırmadan kayıtlı cihazı `InitDx12`'a geçirir. Bu dal için her çağrıda komut listesi cihazı seçildiği sonucu çıkarılamaz.

## Neural Rendering kaynak akışı

`shaders/dlssnr/DlssNr_Dx12.cpp:2116–2118,2252` hedef kaynaktan cihazı edinip `EnsureCapabilityParams(device)` çağrısına verir. 661–678'de gerekli olduğunda `NVNGXProxy::InitDx12(device)` çağrılır ve capability parametreleri istenir. AMD sunum yolunda `dlssnr/amd/PresentExperimental.h:3235–3238` cihazı komut kuyruğundan alıp `FollowSource`'a verir. 2899–2915'te cihaz Context seçiminde kullanılır, 695 ve 697'de Context cihazı Mochizuki ve Daniel arka uçlarına verilir. İncelenen NR yolları `inputs/NVNGX_DLSS_Dx12.cpp:109`'daki dosyaya özel işaretçiyi okumaz. Doğrulama kaynak akışıyla sınırlıdır.

## Komutlar, sonuçlar ve özdenetim

- `git rev-parse HEAD HEAD^{tree} <1.1.5> <1.1.5>^{tree}` iki kaynak kimliğini doğruladı. İlk `git status --porcelain=v1 --untracked-files=all` ve `git diff --name-only <kabul-edilen> --` boş döndü.
- `git grep -niE '<bilinen bildirim ve cihaz takibi simgeleri>' <rev> -- OptiScaler` hem kabul edilmiş kaynakta hem 1.1.5'te eşleşme bulmadı (çıkış 1). `git show <rev>:<path>` ile ilgili yerel Release, Init, Shutdown, cihaz seçimi ve NR gövdeleri incelendi. Eksik üretim bağlantısı bu gövdelerden doğrulandı.
- Her iki upstream Git nesnesinde `git rev-parse <commit> <commit>^`, `git diff-tree --no-commit-id --name-only -r <commit>`, `git show --format= <commit> -- <path>` ve parent gövdelerinin `git show <parent>:<path>` çıktısı incelendi. Her iki parent'ın gerçek ölüm bildirimi ve B5 değişikliklerinin bu durumu tükettiği görüldü. İlgili çalışma ağacı dosyalarının baytları kabul edilmiş blob'larla karşılaştırıldı.
- Ham kaynak seçkileri ve JSON `/tmp/lemmylevni116-evidence/B5/` altında. `local-source.log`, `f5-source.log`, `optiscaler-source.log` ve `result.json` toplam 59.168 bayt. Değişen kaynak SHA-256 listesi boş. `result.json` incelenen sekiz dosyanın blob ve SHA-256 değerlerini içerir.
- Fixture, SDK/COM taklidi, derleme ve test ikilisi üretilmedi. Windows, fiziksel GPU ve oyun testi yapılmadı. Tam CPU kabulü bu raporda yürütülmedi. B4 mutex'inin bulunduğu üç kaynak dosyasının baytları kabul edilmiş ağaçla eşleşti.

## Upstream kaydı

Alınan parça yok. Durdurma kuralı nedeniyle cihaz sınıflandırıcısı, WARP Init koruması, Init log ayrıntısı ve `EnsureD3D12Device` değişikliği atlandı. Parent yaşam döngüsü düzeni de aktarılmadı. Ürün portu olmadığı için `Ported-from` kaydı yok.

- [janblade/OptiScaler-F5-DLSSNR-Multipass@2b9f7b7c8a5ac10bfa8e771fd24ff9600f81e03e](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/commit/2b9f7b7c8a5ac10bfa8e771fd24ff9600f81e03e)
- [optiscaler/OptiScaler@c3b6009ff42f0086976f567c39bba90a751f84b3](https://github.com/optiscaler/OptiScaler/commit/c3b6009ff42f0086976f567c39bba90a751f84b3)

## Kontrolcü: ham kanıt kimlikleri

Bu kaynak inceleme kayıtları son kanıt arşivinde korunur. Tam CPU kabul sonucu ve uzak geri okuma, yama dalındaki B5 checkpointinde ayrıca kaydedilir.

| Dosya | Bayt | SHA-256 |
|---|---:|---|
| f5-source.log | 19073 | d2df83daca3add6109cb6e14c049be9b9f7f5bebea5c5c186ccfd87616926345 |
| local-source.log | 23851 | 2b7f57fff225562ea3df6f4b773d2d9e9bf1194aaff37619e909b1e5214c5e3d |
| optiscaler-source.log | 13403 | ac6680064b7b23928432dc0ba356c0343aae7f572dae3046069d33e8886f5065 |
| result.json | 2841 | f7b07186118b118bd9359f3b5fa00a0f2b6820b65c7a725c0319e31de9addc8c |
