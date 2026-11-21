# Yerel WARP oyun sürücüsü incelemesi

**Kapsam kararı:** Uygulama, kaynak ve gerçek API kullanım şartlarını karşılıyor. Kanıt doğrulama şartı için değişiklik gerekiyor. **Kalite kararı:** Aşağıdaki iki bulgu çözülene kadar CI kabulüne gönderilmemeli.

İncelenen fark `dcf9d46..f2628f397474dbc42db54af6501b54eb6c5be2ac` (19 dosya), ana dala taşınan karşılığı `cb25d17`. Kaynak, test planı ve uygulama raporu karşılaştırıldı. Aşağıdaki üç doğrulayıcı deneyi bağımsız olarak yürütüldü. Geniş test paketi ve derleme tekrarlanmadı.

## P1 — Tamamlanma aralığı ve Present süreleri, sürdürülen çalışma iddiasını tek başına doğrulamıyor

`tests/game_simulation/native/verify.py:192` grup süresinin bitiş eksi başlangıçla eşleşmesini denetliyor. Grup içindeki görüntü/sunum zamanları veya seri wrapper süreleriyle karşılaştırmıyor. `verify.py:210` ardışık bitişler arası 60 saniyeye kadar boşluk bırakıyor. Sürücü ise `driver.cpp:443` içinde 50 ms hedefliyor. Bu fark, iş yaparken geçen süre ile gruplar arasında boşta geçirilen süreyi ayırmayı engelliyor.

İki bağımsız, sentetik tam soak izi diske yazıldı, her birinin kendi SHA-256'sı ile `read_trace` çağrıldı ve aynı `Oracle('soak', ...).run()` yolu izlendi. Her iki deneyde 2–6x sırası, kaynak ve hedef kimlikleri, iki tamponun dönüşümü, pikseller, fence ve gerçek sürücünün beklediği olay sırası korundu.

| Değiştirilen ölçüm | Mevcut sonuç | Tam JSONL SHA-256 |
|---|---|---|
| Yalnız 7 grup, 25 görüntü, grup başına 850 µs işlem, grup bitişleri arasında 50.000 ms. İlk-son bitiş arası 300.000 ms. | Kabul | `f0756141f73616ac079c8e5024434c44e1889c82109079d040f86a21137e34fd` |
| 101 grup, 402 görüntü. Her Present 250.000 µs ve wrapper 250.001 µs. En az iki böyle çağrıyı içeren her grubun bütünü 1 µs. | Kabul | `fbb711649153c5cabe360a3276f889a5e1a7579991720f9f59f76bb492678824` |

**Gerekli düzeltme:** Ardışık soak gruplarında `beginUs[i+1] - endUs[i]` değerini gerçek boş süre olarak denetleyin. 50 ms hedefi ve zamanlayıcı gecikmesini ayırt eden belgeli bir marj kullanın. Örneğin 1 saniye, bu iki örnekteki üç ve 50 saniye boşluğu yakalar. Uzun süren gerçek WARP işi grup süresine girebilir. Grup içi olayların zamanları aynı grubun mikro-saniye aralığına sığmalı (kaydedilen olayların ms çözünürlüğü hesaba katılmalı). Seri `wrapperUs` toplamı, yuvarlama payıyla `workUs` içinde kalmalı. Sonraki grubun başlangıcını öncekinin tam `endUs` değeriyle karşılaştırın. Her arıza için diğer ölçümleri geçerli tutan yeniden hash’lenmiş negatif kontrol ve yavaş ama gerçekten çalışan bir pozitif kontrol ekleyin.

## P2 — İki tamponlu başarılı sunumun tampon ilerleyişi doğrulanmıyor

`tests/game_simulation/native/seams.cpp:13` yerel çağrıdan önceki gerçek indeksi alıyor. `driver.cpp:370` sunuma kadar bunun değişmediğini kontrol ediyor. `verify.py:179` 0 veya 1'i kabul ediyor ve gördüğü indeksleri COM kaynak kimlikleriyle eşliyor. Tüm görüntüler ve sunumlar aynı indekste olduğunda bu eşleme yine geçebiliyor. Sürücü `driver.cpp:142` ve `driver.cpp:146` satırlarında iki tamponlu FLIP_DISCARD oluşturuyor. Bütün görüntü sunumlarında bayraklar sıfır ve sonuç S_OK olmalı.

Üçüncü odaklı sentetik tam izde 402 başarılı sunumun her birinde indeks 0 ve hedef kimliği 42 olarak kaldı. Piksel/fence, NGX paket hedefi, sunum hedefi, olay türleri ve sırası birbiriyle uyumluydu. Yeniden hash’lenen günlük doğrulayıcıyı geçti. SHA-256 `5b48e61be1583c8c3d54b970a17c8196c14d156c81b2a7f802ee4d12cefb38b6`. Bu kontrolün grup aralığı üç saniye olduğundan eski doğrulayıcı üzerinde çalıştırıldı. Düzeltme testinde yalnız tampon değişimini bozan, olağan zamanlamalı bir iz kullanılmalı.

**Gerekli düzeltme:** Yerel `Present/Present1` dönüşünden sonraki gerçek `GetCurrentBackBufferIndex()` değerini kaydedin. İndeks ilerlemesini bu testin bilinen iki tamponlu ve bayraksız S_OK sunumlarında doğrulayın. Sonraki görüntüde seçilen ve geri okunan tamponun önceki çağrının gözlemlenen çıkış indeksiyle eşleşmesini sağlayın. TEST, kilit yüzünden iletilmeyen çağrı ve resize sınırlarında aynı ilerleme kuralı uygulanmamalı. Yeniden hash’lenen bir tam izde sabit tamponu ve ardıl indeksteki kopmayı reddeden kontroller ekleyin.

## Doğrulanan kaynak ve yürütme sınırları

Fabrika aralığı gerçek 468 baytlık 1159–1166 bloğunu, `o_CreateSwapChainForHwnd` ve başarıya bağlı `BindDanielNativeResult` çağrısını içeriyor. Tam production interop/provider, session/bridge ve gerçek Present/Present1 ve IsHostCaller gövdeleri derleme girişlerinde. Test DLL'indeki dönüş adresi, gerçek GetDevice çağrısı ve sorgulanan IUnknown kuyruk kimliğiyle ilişkilendiriliyor. Sunum tamponu, kaynak/hedef ve fence işlemleri gerçek D3D12 kod yollarında. Çıkış görüntüleri tam P3 ve GPU readback'ten geliyor. Sürücünün TEST, kilit reddi, nesil başına ilk S_OK, resize, minimize/restore, iki kuyruk, süreç geneli Evaluate hatası, A'nın bırakılması ve ayrı sağlıklı süreç senaryolarında kaynak incelemesi başka engel göstermedi. Çevrimdışı PE kimlikleri kayıttan geliyorsa doğrulayıcı `locallyRehashed:false` bildiriyor.

Windows üzerindeki çalışma, gerçek piksel ve HRESULT kayıtları, 300 saniyelik oturum ve debug kuyruğu sonucu henüz gözlenmedi. Mevcut derleme kanıtı Linux'tan Windows hedefli yedi birim ve iki PE bağlantısından oluşuyor. LocalPresent dış çevresi ve NGX backend test kodu. Özel Daniel host/model, fiziksel AMD ve panel taraması kapsam dışında.
