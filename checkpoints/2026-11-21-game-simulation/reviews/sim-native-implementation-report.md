# Native oyun simülasyonu uygulama raporu

**Yerel commit** `f2628f397474dbc42db54af6501b54eb6c5be2ac`, dal `simulation/native-game-20261121`. Değişiklikler yalnız `tests/game_simulation/native/` altında, 19 dosya. Üretim sabiti `0682aaf702b94386e37fbe94720b37cd69c7f7ad`, tree `f644d8640f68550d35feaeda20dc6502c3995261`.

**Windows çalıştırması bekliyor.** Linux üzerinde Windows hedefli yedi çeviri birimi derlendi ve iki PE bağlandı. WARP, gerçek HWND, native Present, Evaluate, piksel, 300 saniye ve Windows debug kuyruğu sonuçları bu rapor hazırlanırken henüz ölçülmedi. Ekran taraması, AMD kartı, özel host ve sinir ağı görsel kalitesi ölçüm kapsamı dışında.

## Kaynak ve davranış

`prepare.py` Git blob'larından 15 tam dosya ve 5 kaynak aralığı çıkarır. Bunlar üretim interop/provider/bridge/session, mutex, kamuya açık NGX başlıkları ve desteğidir. Manifestte bütün blob kimlikleri, tam/çıkarılmış SHA-256, başlangıç/bitiş baytları ve satırlar bulunur. Paket ayrıca 18 fixture metni içerir. Gövde aralıkları:

| Gövde | Git kaynağında satırlar | Bayt |
|---|---:|---:|
| IsHostCaller | 369–378 | 426 |
| PresentImpl | 824–873 | 1725 |
| Present1Impl | 1193–1242 | 1782 |
| BindDanielNativeResult | 32–43 | 712 |
| Hwnd fabrika çağrısı + başarıya bağlı Bind | 1159–1166 | 468 |

Sürücü 320×180 görünen popup pencere ve Win32 mesaj döngüsü açar, WARP ve DIRECT kuyruk oluşturur. Gerçek CreateSwapChainForHwnd ve Bind tek kaynak bloğunda çalışır. Test DLL'inin post-call işlev adresi yayımlanır, tam IsHostCaller bu adresi sınıflandırır. Backend, FixtureGetDevice ve IUnknown kimliğiyle kuyruk bağını doğrular. Üretim wrapper'ı, USE_LOCAL_MUTEX ve üretim OwnedMutex kullanır. TEST doğrudan native endpoint'e gider. İkinci iş parçacığı kilidi tuttuğunda DO_NOT_WAIT erken döner. Test çevresinin endpoint gözlemcisi iki gerçek DXGI metodundan önce sayaç ve tampon indeksini alır, gerçek HRESULT ile çağrı süresini saklar. LocalPresent burada gerçek Present/Present1'e yönlendiren kısa bir test sınırıdır. Global/pencere/config bağımlılıkları, NGX export tablosu ve yükleme/başlatma fonksiyonları owned fixture kodudur.

A ve B bağımsız kuyruk, feature ve provider kullanır. Her swapchain nesli hazır olmayı yalnız kendi iletilmiş non-TEST S_OK sonucundan öğrenir. Her görüntü için gerçek kaynak dokusu, gerçek sunum tamponu ve fence tamamlanmasından sonra readback vardır. Kaynak hareketli dikdörtgen ve renk işareti GPU'da çizilir. Owned backend, NGX parametrelerindeki gerçek kaynak dokusunu o anki backbuffer'a CopyResource ile kopyalar ve ayrı alt-kare şekli çizer. Smoke on tam P3 görüntüsünü doğrudan mapped GPU readback'ten saklar. Oracle tam RGB satırlarını ve tüm gruplarda dört örnek pikseli bağımsız hesaplar.

Smoke sırası `early`, `injected`, `game`. Her vaka ayrı çocuk süreçtir. İki negatif vakada A'nın ilk hatasından sonra A ve B'de aynı üretim hata kodu, artmayan backend sayaçları aranır. Sağlıklı süreçte 2–6x, gerçek 320×180→640×360→320×180 ResizeBuffers, minimize/restore, Present1, iki zincir ve A'nın bırakılmasından sonra B'nin üretimi denenir. Soak koşusu 50 ms grup başlangıcı hedefler, ilk ve son tamamlanmış grup arasında ≥300 saniye ister, her tamamlanmış grubu diske akıtır. `beginUs/endUs/workUs` grup süreleridir. `nativeUs/wrapperUs` gerçek native çağrı ve wrapper süreleridir. Bir grup aralığı 60 saniyeyi aşarsa oracle reddeder. Fence 10 saniye, smoke çocuk başına 120 saniye, toplam 300 saniye, soak çocuk 420 saniye.

## Yerel doğrulama

Çalışma dizini `/workspace/scratch/3c3b899aa66a/lemmylevni-sim-native/tests/game_simulation/native`.

```sh
python3 -B prepare.py --repo ../../.. --revision 0682aaf702b94386e37fbe94720b37cd69c7f7ad --out /workspace/scratch/3c3b899aa66a/sim-native-submission
python3 -B /workspace/scratch/3c3b899aa66a/sim-native-submission/test_oracle.py
LD_LIBRARY_PATH=/workspace/scratch/6421d6e9d4e7/build-tools/windows-cross/usr/lib/x86_64-linux-gnu python3 /workspace/scratch/3c3b899aa66a/sim-native-cross.py /workspace/scratch/3c3b899aa66a/sim-native-submission
/workspace/scratch/6421d6e9d4e7/build-tools/pwsh-7.4.6/pwsh -NoProfile -File /workspace/scratch/3c3b899aa66a/sim-native-ps-parse.ps1 -Source /workspace/scratch/3c3b899aa66a/sim-native-submission/run-native.ps1
```

- İlk izin verici oracle, geçerli dosya hash'leriyle geçirilen dokuz bozulmayı kabul etti. Unit test dokuz davranış hatası verdi. Ham log `/workspace/scratch/3c3b899aa66a/sim-native-oracle-red.log`. Son bağımsız semantik oracle aynı kontrol dizisini geçti. Ham log `/workspace/scratch/3c3b899aa66a/sim-native-oracle-green.log`.
- Üretim manifestindeki 20 çıktının tamamı bağımsız olarak yeniden `git cat-file blob` ve kaydedilen bayt sınırlarıyla karşılaştırıldı. Tam blob hash'leri doğrulandı.
- İlk cross derleme uyarılarının incelemesinde fabrika blok seçicisinin C++ `skipParentWrapping {}` başlatıcısını dış scope sanabildiği saptandı. Seçici dengeli iç parantezleri geriye doğru geçecek şekilde düzeltildi. Çıktıda hem gerçek fabrika çağrısı hem başarıya bağlı Bind zorunlu. Son 468 baytlık blok elle incelendi, temiz paketten yeniden derlendi ve bağlandı.
- Tüm gerçek clang-cl/lld girişleri ve çıktıları `/workspace/scratch/3c3b899aa66a/sim-native-submission-obj/*.cmd.json` ve `*.log`. Yedi derleme ve iki bağlama sıfır çıktı koduyla tamamlandı. PE32+ x86-64 EXE SHA-256 `b3be1f69943711cac3a5fe77b17c140200356352f5565a0fbcc9ca792a54f2a9`, DLL `9b638a974dd3d923d41e56f8d85c3b1d74358ee0550c34cd36b75a392710bdd3`. Bunlar yalnız Linux cross build kimlikleridir. Windows CI kendi derlemesini ayrıca hash'ler.
- PowerShell 7.4.6 parser sıfır hata verdi. Ham kayıt `/workspace/scratch/3c3b899aa66a/sim-native-ps-parse.json`.
- `git diff --cached --check` geçti, commit sonrası çalışma ağacı temiz. Uzak depoya dokunulmadı.

## CI ve teslim arayüzü

Üretilen dizinde `run-native.ps1 -OutDir YENİ_DİZİN -Profile smoke|soak`. Sonra `python -B verify.py --evidence YENİ_DİZİN --record YENİ_JSON`. Başarılı WARP çalışması sonrası smoke verifier gerçek oyun izinin dört kopyasında TEST readiness, paket indeksi, nesil ve pikseli değiştirir, her kopyanın SHA-256'sını günceller ve semantik ret ister. Başarısız trace üretim sonucunu gizlemez. CI'ın kaydi PE hash'leri çevrimdışı doğrulamada `locallyRehashed:false`, yerel PE mevcutsa yeniden hash kontrolünde `true` olur. Dış aktarıma JSON/JSONL, P3 PPM ve metin logları yeterlidir. Hazırlanmış paket `/workspace/scratch/3c3b899aa66a/sim-native-submission`.

## Bağımsız inceleme sonrası düzeltme, 1. tur

**Commit** `45346c4a2d3743d6cc35221a15f504d536c222c1`, ebeveyn `f2628f397474dbc42db54af6501b54eb6c5be2ac`. Altı test/simülasyon dosyası değişti. Ana dal karşılığı `4d73d96`. Aşağıdaki izler yerel sentetik oracle kontrolleridir. Windows WARP çalışma zamanı bu aşamada henüz yürütülmedi.

P1 için her grubun ilk ve son olayı gerçek mikrosaniye başlangıç/bitişinin milisaniye kovalarına sığmalı. Aradaki olaylar monotonluk denetiminden geçer. Seri wrapper sürelerinin toplamı grup iş süresini aşamaz. Bir grubun başlangıcı önceki grubun tam mikrosaniye bitişinden erken olamaz. Soak için `idle = gelecek.beginUs − önceki.endUs` ve `idealIdle = max(0, 50000 − önceki.workUs)`. Her boşluk ≤1 saniye; bütün pozitif `idle−idealIdle` fazlalarının toplamı ≤max(1 saniye, tamamlanmış oturum süresinin %5'i). Kısa boşluklar uzun boşlukları mahsup etmez. Yavaş gerçek çalışmaya FPS tabanı uygulanmadı. Windows sürücüsü 50 ms hedef için yüksek çözünürlüklü, process-yerel bekletme zamanlayıcısı kullanır.

P2 için gerçek Present ve Present1 öncesinde ve sonrasında iki bağımsız GetCurrentBackBufferIndex okunur. Sıfır bayraklı S_OK fiziksel iki indeks arasında dönmeli, bir sonraki görüntü geri okuması önceki post-indeksi kullanmalı. TEST gerçek pre/post bildirir ve dönmesi gerekmez, kilit reddi her iki alanı −1 bildirir, resize indeks geçmişini sıfırlar.

Yerel komutlar:

```sh
python3 -B test_oracle.py > /workspace/scratch/3c3b899aa66a/sim-native-round1-red.log 2>&1
python3 -B -m unittest -v test_oracle > /workspace/scratch/3c3b899aa66a/sim-native-round1-green.log 2>&1
python3 -B /workspace/scratch/3c3b899aa66a/sim-native-round1-prove.py > /workspace/scratch/3c3b899aa66a/sim-native-round1-controlled-evidence.json
python3 -B prepare.py --repo ../../.. --revision 0682aaf702b94386e37fbe94720b37cd69c7f7ad --out /workspace/scratch/3c3b899aa66a/sim-native-round1-final
LD_LIBRARY_PATH=/workspace/scratch/6421d6e9d4e7/build-tools/windows-cross/usr/lib/x86_64-linux-gnu python3 /workspace/scratch/3c3b899aa66a/sim-native-cross.py /workspace/scratch/3c3b899aa66a/sim-native-round1-final
```

İlk komut eski verifier üzerinde yedi davranış başarısızlığı verdi. Son dokuz unittest 3,370 saniyede tamamlandı, çıkış 0. Her yeniden oynatma tam JSONL yazıp dosyanın kendi SHA-256'sıyla read_trace + Oracle.run yolundan geçti. İki olumlu kontrol 300.000 ms'yi karşıladı. 50 ms hedefli iz 6.001 grup, 24.002 görüntü ve 0 µs fazladan boşluk içeriyordu. Yavaş yoğun iz 31 adet 10 saniyelik grup ve 122 görüntü içeriyordu. En uzun tek boşluk, toplam %10 boşluk, aşırı seri wrapper süresi, grup dışında zaman, 1 µs örtüşme, sabit tampon ve ardıl indeks kopması ayrı ayrı ilgili anlamsal denetimde reddedildi. Dokuz tam SHA-256, bayt boyları ve özgün ret metinleri `/workspace/scratch/3c3b899aa66a/sim-native-round1-controlled-evidence.json` içinde.

Son commit'in temiz paketinde yedi cross derleme ve iki link sıfır çıkış koduyla tamamlandı. Komutlar ve ham çıktılar `/workspace/scratch/3c3b899aa66a/sim-native-round1-final-obj/*.cmd.json` ve `*.log`. PE32+ EXE SHA-256 `10124ab2c4919a5d89932a6d1cf68a9691a41fc927453670834a2f8b3136c04e`, DLL `e86c3fd5bbd83eda4a40a6ea275693dd1f99b2e1b017b93387941964fc1096c3`. Bu PE'ler yerel cross build kimliğidir.

## Windows R1 incelemesi ve R2 adayı

R2 aday commit 8a36d780ef7df5cff3062b641a3e07bd7a8d912c. R1 çalışma 44853682549, job 136690718179. Smoke manifestinin 16 metin dosyası ve manifestteki SHA-256'lar yeniden kontrol edildi. `early` ve `injected` süreçlerinin tam semantik izleri kabul edildi. Sağlıklı `game` çocuğunun son kalıcı kaydı 2x ve 3x gruplarının tamamlandığı 222,093 µs. Beş sunulan görüntü, ilk kaynak+çıktıların dört tam P3 dosyası, kuyruk ve post-indeksler bağımsız oracle ile doğrulandı. Son gerçek Present1 S_OK, tampon 0→1. Fence 6 bu Present1'den önceki readback'i tamamlamış. Çocuk timeout olmadan 2173 ile sonlanmış. Stderr boş. Önceki kod JSONL'yi gruplarda flush ettiğinden 222 ms sonrası hangi API'nin döndüğü bilinmiyor. Bu veri, 2173'ün HRESULT olduğu, eski referans sızıntısı bulunduğu veya üretimde kusur bulunduğu sonucunu desteklemiyor.

Microsoft'un D3D12Fullscreen örneğinde OnSizeChanged, bağlı kuyruğa yeni bir sinyal gönderip tamamlanmasını bekledikten sonra eski kaynakları bırakıyor ve ResizeBuffers çağırıyor. R1'de eksik olan bu sıralama R2 fixture adayında eklendi. Bekleme 10 saniye ile sınırlı. Aynı render listesi, allocator ve RTV heap kullanılıyor. Bu düzeltmenin R1 çıkışına etkisini Windows R2 belirleyecek. Kaynak: https://github.com/microsoft/DirectX-Graphics-Samples/blob/master/Samples/Desktop/D3D12Fullscreen/src/D3D12Fullscreen.cpp

R2'de smoke ham JSONL her olayda flush ediliyor. Resize ve ardından çalışan sağlıklı oyun aşamaları, yerel API'ye girmeden ve geri dönünce stderr'e saat, ad ve özgün dönüş değerini yazıp flush ediyor. HWND, kuyruk sinyal/fence beklemesi, eski kaynak Release, ResizeBuffers, kaynak/RTV/readback oluşturma, mesaj dağıtımı, probe, Present ve Evaluate ayrıştırılıyor. GetDeviceRemovedReason ile artımlı DXGI debug kuyruğu resize sınırlarında okunuyor. ID3D12InfoQueue1 destekleniyorsa ERROR/CORRUPTION runtime callback içinde doğrudan stderr'e yazılıyor. Hr ve Require ilk hatayı nesneler unwind edilmeden kaydediyor. Sonucun yorumlanması için tüm oracle ve API başarı eşikleri korunuyor. Üretim blob'ları, manifest aralıkları, özel host ve model değişmedi.

Çalıştırılan komutlar:

```sh
python3 -B prepare.py --repo ../../.. --revision 0682aaf702b94386e37fbe94720b37cd69c7f7ad --out /workspace/scratch/3c3b899aa66a/sim-native-r2-prelim
LD_LIBRARY_PATH=/workspace/scratch/6421d6e9d4e7/build-tools/windows-cross/usr/lib/x86_64-linux-gnu python3 /workspace/scratch/3c3b899aa66a/sim-native-cross.py /workspace/scratch/3c3b899aa66a/sim-native-r2-prelim
python3 -B -m unittest -v test_oracle > /workspace/scratch/3c3b899aa66a/sim-native-r2-oracle.log 2>&1
git diff --cached --check
```

Yedi cross derleme ve iki link exit 0. Yerel EXE SHA-256 `261d82444c85cacc7d1b865b4a580cb2090893b820348bc47bd5f08744ea77cd`, DLL `b6215be80e710ba7df0754fd02b1e08eb1c682a6aeb3f4927ec43730bbc888d6`. Bağlayıcı/derleyici kayıtları `/workspace/scratch/3c3b899aa66a/sim-native-r2-prelim-obj/`. Dokuz oracle testi 3,356 saniyede başarılı. R1 kanıtı değiştirilmedi. R2 Windows çalıştırması bu rapor yazıldığında bekliyor.

## R2 adayı son inceleme düzeltmesi

Önceki commit `8a36d780ef7df5cff3062b641a3e07bd7a8d912c`, yeni commit `54a4a8e1104c2ee62b738705973342d793316ae2`. Yalnız `driver.cpp` değişti. Bütün zincirler artık `RunCase` dönüşünde yok oluyor; kaynak, liste, allocator, fence ve kuyruk bırakıldıktan sonra `CheckDebug` çalışıyor. Normal yolda callback kaydı HRESULT kontrol edilerek kapatılıyor ve son atomik hata sayısı okunuyor. İstisna yolunda Device yıkıcısındaki güvenli unregister korunuyor. Device kapsamı da bittikten sonra atomik ciddi hata sayısı başarılı `end` ve süreç çıkışı öncesi tekrar sınanıyor.

`wrapperUs` saat okumaları doğrudan PresentImpl/Present1Impl çağrısını çevreliyor. İki tanı stderr yazımı/flush ölçümün dışına alındı. Eski ve yeni kaynaklardan gerçek ölçüm bloğunu çıkaran yerel, sanal saatli C++ kontrolünde Stage girişine 700 µs, çıkışına 1100 µs eklendi. 37 ve 53 µs süren iki wrapper önceki kodda 1837 ve 1853 µs raporlarken düzeltilmiş kodda 37 ve 53 µs raporladı; karşılık gelen dönüş değerleri 20 ve 21 korundu.

Doğrulama komutları:
```sh
python3 -B /workspace/scratch/3c3b899aa66a/sim-native-r2-wrapper-timing-proof.py
python3 -B -m unittest -v test_oracle
python3 -B prepare.py --repo ../../.. --revision 0682aaf702b94386e37fbe94720b37cd69c7f7ad --out /workspace/scratch/3c3b899aa66a/sim-native-r2-timing-final
LD_LIBRARY_PATH=/workspace/scratch/6421d6e9d4e7/build-tools/windows-cross/usr/lib/x86_64-linux-gnu python3 /workspace/scratch/3c3b899aa66a/sim-native-cross.py /workspace/scratch/3c3b899aa66a/sim-native-r2-timing-final
```

Dokuz oracle testi 3,495 saniyede geçti. Yedi Windows x64 cross derlemesi ve iki PE bağlantısı exit 0. Son cross EXE SHA-256 `79eb156d8ea1bfc288a930d935074b1100e2b3888a966841b00f9dcdb3ec1274`, DLL `91d559f70f3d97333494724a81fb5dc8a9aa2d13a46b8cad6994b13d526a6a0e`. Ham kayıtlar `sim-native-r2-wrapper-timing-proof.log`, `sim-native-r2-timing-oracle.log` ve `sim-native-r2-timing-final-obj/` içinde. R1 2173 nedenine ilişkin yeni bir sonuç çıkmadı. Üretim ve oracle kaynakları değişmedi. R2 Windows koşusu bekliyor.

## Gerçek R2 sonucu ve R3 kapanış düzeltmesi

R2 run `44855113255`, job `136695373644`, ana kaynak `386b719`, native kaynak `54a4a8e1104c2ee62b738705973342d793316ae2`. R3 native aday `54a1637bfbee95c048abea211fe112cbfa81a8d8`.

R2 kanıt bölgesi `/workspace/scratch/3c3b899aa66a/simulation-native-r2/evidence/smoke`. 22 metin verisinin SHA-256'sı manifest ile eşleşti. Early ve injected tam izleri tekrar bağımsız oracle ile kabul edildi. Sağlıklı sürecin mevcut öneki 25 görüntü, 10 tam doğrulanmış P3, her iki resize, minimize/restore, 2x–6x ve B'nin ilk 3x grubunu karşılıyor. Son geçerli kayıt A nesil 3, kaynak 6, tamamlanma 1.101.683 µs. A'nın son görüntüsünün readback fence'i 25, ardından Present1 S_OK. Son callback 1.102.924 µs'de, D3D12 category 9, severity 1, id 921. Yerel iletide, 0x24787bb8e50 kaynağının 0x247861e3770 komut kuyruğunda GPU işlemi sürerken son kez bırakıldığı açıkça kaydedildi. Ölçülen ilgili IUnknown kimlikleri sırasıyla 0x24787bb8e20 ve 0x247861e3740; her iki adres 0x30 farklı. Debug arayüz adresleri ile IUnknown sayısal olarak eşit kabul edilmedi. Açık Retire giriş/çıkış işareti R2'de yoktu; A'nın sıradaki kod yolu ve retire satırının yokluğu kapanış sınırını gösteriyor. Sağlıklı çocuk 2173 ile sonlandı. R1 için benzer neden kanıtlanmadı.

R3 fixture kapanışının ilk işlemi ilgili zincirin doğrudan oluşturma kuyruğuna yeni bir fence sinyali verip en fazla 10 s tamamlanmasını beklemek. Provider ReleaseFeature/Shutdown1, wrapper ve native swapchain'in bırakılması, DestroyWindow ve fence olayının kapatılması bu başarıdan sonra gerçekleşiyor. Stderr tüm kapanış aşamalarında girilen zincir/nesil, sinyal ve gerçek API dönüşlerini işaretliyor. Aynı Retire yolu A, B, negative children ve süreli soak kapanışında çalışıyor. Oracle/üretim değişmedi. Hata ve timeout hâlâ başarısız çıkış. R3 henüz Windows'ta çalıştırılmadı.

```sh
python3 -B prepare.py --repo ../../.. --revision 0682aaf702b94386e37fbe94720b37cd69c7f7ad --out /workspace/scratch/3c3b899aa66a/sim-native-r3-retire
LD_LIBRARY_PATH=/workspace/scratch/6421d6e9d4e7/build-tools/windows-cross/usr/lib/x86_64-linux-gnu python3 /workspace/scratch/3c3b899aa66a/sim-native-cross.py /workspace/scratch/3c3b899aa66a/sim-native-r3-retire
python3 -B -m unittest -v test_oracle
```

Yedi cross derleme, iki PE linki ve dokuz oracle testi exit 0. Oracle çalışma süresi 3,539 s. Ham kayıtlar `sim-native-r3-oracle.log` ve `sim-native-r3-retire-obj/`. Cross EXE SHA-256 `e14356b9f07c51ad6f5a82b93f44bcd35d58b215558fb45a308ba2495c35633b`, DLL `9a8e17a703870b191a7cd0d0c860e69f870869cc1819d518e75ccc2356d6f270`.
