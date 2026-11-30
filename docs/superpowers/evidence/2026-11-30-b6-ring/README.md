# B6 — OpenGL FG kopya halkası

## Kapsam ve sınır

İki bağımsız hedef dokusu, allocator ve command list; her yuvanın kendi kopya fence değeri ve kalıcı event kaydı var. Her Present sonundaki 4000 ms bekleme kaldırıldı. Yalnız tekrar kullanılacak yuvanın önceki kopyası bitmemişse en fazla 100 ms beklenir. Zaman aşımında yeni Execute, Signal veya SDK etiketi yapılmaz; oturum kalıcı olarak kapatılmaz.

Gerçek OpenGL geçişinin `shared`/`overlay` girişleri hâlâ tek çifttir. `CanWrite`, bu kaynakları okumakta olan bir kopya varsa beklemeden false döner ve native kareyi görünür bırakır. İki ayrı girişle çalışan fixture sonucu, gerçek GL yolunda iki tamamlanmamış girişin üst üste yazılabildiği veya oyun FPS artışı ölçüldüğü anlamına gelmez. Bu nedenle ürün maddesinin kapsamı **KISMİ** olarak raporlanır.

## Kaynak ve kuyruk kanıtı

- `FgChildPresenter.h::Create` aynı queue nesnesini `workQueue` içinde tutar ve `D3D12InitFromSwapChainDesc` çağrısına verir. `Present`, başka queue nesnesini reddeder. Kopya listesi bu queue üzerinde yürütülür.
- Hudless renk `UNTIL_NEXT_PRESENT` geçerliliği ile etiketlenir. Depodaki resmi XeSS-FG kılavuzunun Resource Tagging bölümü, eşleşen Present sonrasında aynı sıradaki GPU yazmaları ile yeniden kullanımı gösterir (`external/xess/doc/xess_fg_developer_guide_english.md`, 734–760). Bu sözleşme SDK'nın özel kuyruklarının CPU'da bitmiş sayılması değildir.
- SDK Present sonrasında sıradaki kopyanın aynı queue üzerinde yazılması mümkündür. Allocator yeniden kullanımı ve CPU/GL giriş yazması ise gerçek kopya fence tamamlanmasına bağlıdır.
- Barrier dizisi aynı kaldı: backbuffer PRESENT→COPY_DEST→PRESENT; hudless COMMON→COPY_DEST→COMMON. Yeni fixture gerçek Create/Present gövdeleriyle bu sırayı ve kayıtlı kuyruk kimliğini izler.

## Kaynak sahipliği

Giriş, backbuffer, allocator/list ve hedef kaynakları GPU kullanımı bitmeden bırakılmaz. Signal başarısızlığında belirsiz submit retirement'a alınır. SDK etiketi veya Present başarısızlığında eski güvenli retirement/destroy davranışı korunur. Destroy reddinde oturum yeniden kullanılmaz.

100 ms zaman aşımı event'i kapatmaz. Aynı fence değeri için yeniden event kaydı yapılmaz. Başarısız/spurious wake, tamamlanma kanıtı sayılmaz. Event yalnız kaydı kapsayan retirement tamamlanması veya cihaz kaybından sonra kapatılır.

## RED → GREEN

Yeni `tests/test_gl_child_ring113.py` gerçek üretim Create/Present/CanWrite/Step/Release gövdelerini kontrollü Win32/D3D12/SDK sınırlarında çalıştırır. Exact base RED: derleme 0, dokuz davranış vakasının dokuzu başarısız. Eski ilk Present 4000 ms grant ile bekledi; bekleyen event'i kapatma sayacı 1 oldu.

Geliştirme adayı: dokuz vaka GREEN. İlk iki farklı girişte bekleme 0, hudless/allocator/list kimlikleri farklı. Halka yeniden kullanımında grant 100 ms, timeout sırasında submit 0. Event kaydı 1, tamamlanmadan Close 0; false wake sonrası yeniden kullanım yok. Sonraki tamamlanmada aynı oturum devam ediyor. Kayıtlı queue ile Execute queue aynı; yabancı queue reddediliyor.

Eski GL lifetime testi: 19 senaryo ve 340 assertion GREEN. Signal/Off/Destroy/partial tag/GL giriş yazma korumaları kaldırılmadı. Event/arm/timeout vakaları artık ilk kopyanın sonundan tekrar kullanılan yuvanın admission sınırına taşındı. Timeout artık kalıcı başarısızlık beklemiyor; gerçek parent yöntemlerinde girişin yeniden yazılmaması ve sonradan devam etmesi bekleniyor.

`native_guides162_fixture.cpp.in` yalnız B1'in eklediği `lastGuideSafety.delayedUsable=false` ve `fgReader.queue=nullptr` mock alanlarıyla güncellendi. F5 üretim kodu veya B4 bekleme sınırı eklenmedi.

## Kabul

İlk tam kabul **7/7 grup, 152/152 vaka GREEN**, 22,949 saniye. İkinci deneme kullanılmadı. Kök üretim incelemesi ve bağımsız fixture incelemesinde Critical/Important bulgu yok.

| Grup | Geçen vaka | Ek gözlem |
|---|---:|---|
| Yeni halka | 9 | İlk iki Present 0 wait; reuse grant 100 ms |
| GL parent/child lifetime | 19 | 340 assertion |
| Child diagnostics | 47 | 772 assertion |
| Child MFG settings | 1 | Mevcut ayar/kapasite kanıtları |
| Native guides | 36 | 48 admission interleaving alt denetimi |
| Vulkan child/producer | 28 | 16 lifetime + 12 producer |
| Vulkan parent NR | 12 | Mevcut kopya/retirement korumaları |

Koşu boyunca 11.936 kaynak dosyası değişmedi. Önce/sonra manifest SHA-256:
`84011eeb8666b8c0ba9ec69d1d65729a67c810c1a0950f4d12d988ec0b24b881`.
GL parent, Vulkan, XeLL ve F5 üretim kaynakları B5 commit'i ile aynıdır. `acceptance-1.json` gerçek komutlar, çıkış kodları, süreler ve log SHA-256 değerlerini içerir. CPU fixture kabulü sağlandı; tek GL giriş sınırlaması nedeniyle ürün kapsamı KISMİ kalır. Tüm 53 CPU grubu ve native derleme sonraki ortak D kapısıdır; bu maddede çalıştırılmış sayılmadı.

Windows süreçleri, gerçek XeFG SDK, fiziksel GPU ve oyun çalıştırılmadı. Sayılar CPU fixture gözlemleridir; gerçek bekleme/GPU süresi veya oyun performansı ölçümü değildir.
