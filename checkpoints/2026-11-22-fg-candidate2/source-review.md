# Candidate.2 birleşik kaynak incelemesi

**Karar — Ready.** Kaynak dondurulabilir. İncelenen temiz commit `147dd9101bccd6fd0db750daa4756446e915b0e2`, ağaç `4dc9af38012d2b80c1ab144510f014e6ad6fcfd8`, karşılaştırma tabanı `87b0117996af4d554af94d0f34100e7b149f07fc`. Açık Critical 0, Important 0. Tüm dalın değişen üretim, test ve teslim kaynakları değerlendirildi. Son fark denetimi ve çalışma ağacı temiz. İncelemede çalıştırılan 15 üretim/test girdisinin SHA-256 değeri son commit'in Git nesneleriyle eşleşti.

## Önceki donmuş kaynaktan sonra

Önceki 6768cd16 çalışmasında tam CPU akışının 21 adımından 18'i geçti. Üç adım eski test sürücülerinde durdu. İlk sonucun kaydı korunuyor. Bu incelemedeki son commit yalnız sekiz test dosyasını değiştiriyor. Üretim ağacının iki commit'teki Git nesnesi aynı (`5888fb332486981227bf6db639a64e9a796d641f`). Paketleyici, iş akışı ve belgelerde de fark yok. Önceki kırmızı/yeşil üretim kanıtının kaynağa bağlılığı korunuyor.

Yeni sürücülerde test beklentilerinin korunması ve yeni yeniden kullanım/nesil kontrolleri ayrı incelendi. Dokuz Daniel süreci ve scoped XeFG sonuçları `review-fixtures.md`, `daniel-fixture-fix/final-verification.json` ve `final-fixtures/` altında. Tam CPU ve sürüm doğrulaması yeni commit için ayrıca yürütülecek.

## Bulunan ve düzeltilen kusurlar

| Durum | Eski sonuç | Son kaynaktaki sonuç |
|---|---|---|
| Özel NR damgası bulunmayan COM alias'ı, belirsiz kimlik ve kapanış | Başarısız tam Off sonrasında iki DXGI girişinde de alias çağrısı SDK açıkken native başarı verdi. Kapanışta doğrudan geçiş vardı. | İlk ve iç çağrılar gerçek COM kimliğiyle sınıflandırılıyor. Kimlik sorgusunun geri çağrısı arada sağlayıcıyı değiştirirse karar reddediliyor. Sahip ve belirsiz kimlik güvenlik denetiminden geçiyor. Doğrulanmış yabancı ve TEST iletiliyor. Başarılı Off sonrasında alias gerçek sunuma dönebiliyor. |
| Kare kaynağı sorgulanırken sağlayıcı değişimi | `GetPrivateData` geri çağrısında B yayımlanınca A'nın HUDless dokusu B'nin yuvasına kabul edildi. | Aynı bağımsız deneyde kabul 0, B'deki eski doku 0, SDK etiketi 0. |
| SDK token sorgusu sırasında aynı adreste bağlam nesli değişimi | `GetNewFrameToken` geri çağrısındaki yenilenmeden sonra eski derinlik etiketi SDK'ya bir kez iletildi. | Aynı bağımsız deneyde kabul 0, SDK etiketi 0 ve eski yuva boş. |

Alanlar `FG_Hooks.cpp:86` ve `:100`, `Streamline_Inputs.cpp:435` ve `:516`, `DLSSG_Dx12.cpp:707` ve `:918`. Bağımsız önce/sonra kanıtları `integrated-review/alias-red.log`, `collector-red.log`, `collector-green.log` ve `owner-green/run.log` içinde. `guide-review-fix/owner-red.log` kapanış yolunun eski sonucunu da içeriyor.

## Kaynak ve davranış

Kılavuz biçimi uyuşmazlığı tam SDK Off talebi bırakıyor. Eski Dispatch yakaladığı dönemle yeni bağlamı On yapamıyor. Gerçek native sunum Off kanıtını işlem boyunca koruyor. Yalnız aynı doğrulanmış sağlayıcı/nesil/zincir gerçek native çağrı içindeyken devam izni verebiliyor. COM kimlik sorgusu, TEST ve yabancı iç çağrı üstteki izni başka çağrıya taşıyamıyor.

Kalıcı SL2 toplayıcısı sağlayıcı/bağlam nesline ve swapchain'e bağlı. Geçerli geç etiket, modern sıfır, 32 bit sarım, halkadan düşmüş kimlik ve kimliksiz eski API yolu için davranışlar ayrı sınandı. PCL render-submit sayaçları aynı toplayıcı rezervasyonunda çalışıyor. Ertelenmiş present marker kendi nesliyle uygulanıyor. Yeni nesilde daha önce kullanılmış bir açık kaynak kimliği, o neslin sabitleriyle tekrar doğrulanana kadar reddedilebiliyor.

- XeFG'de yeni SDK bağlamı Off durumunu başlatıyor. Başarısız SDK geçişi belirsiz kalıyor. Doğrulanmış Off, değişiklik ile gerçek iletimi karşılıklı dışlayan rezervasyonla korunuyor. İç sunum, yalnızca gerçek çağrı sırasında aynı sağlayıcı/COM kimliği/kabul dönemi/SDK nesline ait hazırlığı kullanabiliyor. TEST veya bağımsız iletilmiş iç çağrının bozduğu örnek sayaç, dinamik denetim, gecikme, ortalama ve iz tüketicilerine kullanılabilir sonuç vermiyor. Tanı çıktısı ve eşleştirme alanları incelendi. Dinamik 1X'ten çıkışta geciken manuel açılış yeniden deneniyor.
- İsteğe bağlı DXGI menü dalı DO_NOT_WAIT üzerinde kendi mutex ve çizim kaynaklarından önce çıkıyor. Daha önceki NR ve ekran görüntüsü aşamaları korunuyor. Yalnız bu bayrağı kullanan oyunlarda menünün çizilmeyeceği teslim belgelerinde yazıyor.
- OpenGL'de Execute'dan önce kopyalanacak görüntüler, komut kaynağı ve kuyruk tutuluyor. Signal kabul edilmeden emeklilik için tamamlanma seri numarası üretilmiyor. Normal karede var olan sınırlı beklemenin ardından çit tekrar okunuyor. Hareket/derinlik, üreticinin kilidi altında dışarı veriliyor. Aynı cihazdaki başka kuyruk veya kaynak Follow üzerinden o depoya yazamıyor. Diğer cihaz kendi Context nesnesini seçebiliyor. Yeniden boyutlandırma kiralama sırasında erteleniyor. Sağlıklı Present veya başarılı XeFG Destroy kullanım hakkını bırakıyor. Kısmi etiket ile reddedilen XeFG Destroy bu hakkı koruyor. Gerçek XeLL Destroy reddedilirse kayıtlı sarmalayıcı korunuyor. XeFG zaten başarıyla yok edildiğinde gereksiz kılavuz karantinası oluşmuyor. Oyunun normal OpenGL takası ayrı yolda iletiliyor.
- Daniel arşivinin 46.927.379 bayt ve beklenen SHA-256 ile kaynaktan ve paket içindeki son kopyadan doğrulanması, isteğe bağlı kurulumun metadata'da doğrudan kurulu çalışma zamanından ayrılması ve candidate.1 yükseltme tabanının manifest mühürleriyle doğrulanması kaynakta mevcut. Kaynak arşivi ve paket aynı Git kimliğine bağlanıyor.

## Doğrulama sınırı

Son sekiz hedefli bütünleşme grubunun tamamı 0 çıkış koduyla bitti. SL2 toplayıcısı 47, DLSSG biçim/sunum sınaması 60, XeFG sunum güvenliği 75, XeFG durum/telemetri 93, DLSSG aralıkları 21, beklemeyen sunum 86 ve XeFG kabul sınaması 44 denetim içeriyor. Diğer grup ANR kısa kılavuz kaybı/iyileşme senaryolarını çalıştırdı. OpenGL düzeltmesinin 17 üretim senaryosunda 270 denetim geçti. Kayıtlar `integration-final-guides/results.json` ve `gl-review-fix/lifetime/results.json` içinde.

Bu karar kaynak için geçerli. Aynı temiz kaynaktan altı Windows PE rolü, tam sürüm CPU akışı, üç kurulum/yükseltme matrisi ve kaynak ZIP'inden bağımsız geri yükleme ayrı teslim kabulüne ait. Fiziksel GPU/Windows oyunu, özel Daniel hostu/modeli, görünür FPS, uçtan uca gecikme veya görsel kalite ölçülmedi. Ayrı Vulkan çocuk yolu ve sürücünün özel kuyruklarının gerçek donanım davranışı değerlendirilmedi.
