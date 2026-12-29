# DX9 kapanış kaydı ve CoD2 gecikmesinin kaynağı

## DX9-LOG-01 · Test okuyucusu · P3 · N dışında

[Özgün kırmızı kayıt](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52561062029/job/162631673021) 29 Aralık 2026 UTC saatine göre classic için 16.30.25,930 ve Ex için 16.32.16,869 civarında 108 nesil ve 864 ölçüm karesi bildirdi. Ex istemcisinin PASS satırından yaklaşık 101 ms sonra PowerShell, dx9-host.log paylaşım hatası bildirdi. Bunlar Actions kayıt zamanlarıdır. Dosyayı hangi işlemin kilitlediği bu kayıtla belirlenemiyor.

- [Özgün betik, 83–111](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/tests/lemmylevni2/cod2_reset222.ps1#L83-L111) yalnız istemciyi bekliyor. Satır 94'te tanılama amaçlı ilk okuma, 96–111'deki çıkış, kimlik, Present ve nesil doğrulamalarını engelledi. Satır 98'de aynı dosyanın bağımsız ikinci okuması da korunmuyordu.
- [Yardımcı yazıcısı](../../../tools/dx9-x86/host.cpp#L29-L45) her satır için dosyayı açıp kapatıyor. [Köprü](../../../tools/dx9-x86/bridge.h#L776-L799) yardımcıyı istemciye bağlı Windows iş nesnesine alıyor. [Proxy](../../../tools/dx9-x86/proxy.cpp#L368-L369), DllMain sırasında D3D9Ex kilitlenmesini önlemek için köprü nesnesini orada yok etmiyor. İş nesnesinin son tanıtıcısı kapanınca süreç sonlandırılabildiğinden, `Host::Run` içinde açık bir Quit mesajı alındığı varsayılamaz. Süreç çıkışı, düzenli Quit ve kaynakların oturum içindeki ömrü ayrı konulardır.
- [Test değişikliği](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4448c4eebd44f1718a518cf6b7bf064d038feba9) oyun PID'si, üst süreç, tekil EXE yolu ve kanala göre yardımcıyı seçer. İki işlem tanıtıcısını tutar. Yardımcı çıkışı en çok 10 saniye, dosyanın özel okuma için açılması her dosyada en çok 5 saniye beklenir. İki çıkışın sıfır olması, son ACK, eksiksiz satırlar, kimlik, ilk ve her 600'üncü Present, bütün yüzey eşleşmeleri zorunludur. İstemcinin son onayı ve kapanış başlangıcı test uygulamasında zaman damgalıdır. Zaman çizelgesi değerlendirilirken UTC alanına göre sıralanır. Yalnız bu iki işlemin ve günlük kilidinin sona ermesi kontrol edilir. Canlı GPU nesne sayısı çıkarılamaz.
- [Olumsuz kontroller](../../../tests/lemmylevni2/cod2_reader_test222.ps1) taşınabilir PowerShell 7.7.1 ve Linux üzerinde temiz örnek ile denetimli gecikmiş kapanışı kabul etti. Beklenen 18 reddin 18'i gerçekleşti. Kilitli, eksik, kesik, takılmış, kimliği veya çıkışı yanlış örnekler, tutmayan yüzey ve Present örnekleri dahildir. Bu yerel sınama Windows uygulamasını çalıştırmaz. [Önceki 9 nesillik başarılı iki uygulama kaydındaki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541181277/job/162618933485) satırlar da yalnız ayrıştırıcı denemesinde kullanıldı. O deneme için eklenmiş zaman ve çıkış alanları ölçüm değildir.

Doğrulanmış tam paketi ve imzalı WARP 1.0.23 dizinini kullanan x86 MSVC ortamında Windows PowerShell 5.1 komutları aşağıdadır. NR ve FG kapalıdır. Tek komut hem classic hem Ex için ayrı geçici kurulum yapar.

~~~powershell
& tests\lemmylevni2\cod2_reader_test222.ps1
& tests\lemmylevni2\cod2_reset222.ps1 -Rounds 12 -Frames 8 -Package $paket -Warp $warpBin
~~~

## DX9-MODEL-01 · Sentetik gecikme · Ürün önemi atanmadı · N dışında

[Önceki gözlem](../COD2.md) aynı girdide tekrarlandı. 6,6–7,0 ms ilave süre ikinci 350 ms yapay duraklamayı **içeren** 1099 → 1100 aralığındadır. 1100 → 1101 aralığında fark altı çizelgede de 0 ms. Etki bir sürüm gerilemesi olarak saptanmadı. Gerçek oyun, gerçek NR çalışması, taranmış ekran, giriş gecikmesi veya fiziksel boyut değişikliği ölçülmedi.

**Yöntem**

İki sürümün [Latency219.h](../../../tools/dx9-x86/Latency219.h) SHA-256 değeri aynı, `1033b536ba5256a7229b97156cda978d445604d6c7ba996476068cb357e7bdd8`. Her iki başlıkla aynı [2.1.22 benzetimi](../../../tests/latency219.cpp#L429-L451) g++ 14.2.0, C++20 ve -O2 kullanılarak çalıştırıldı. Karşılaştırılan seçenekler geç başlatma kapalı (Off) ve açık (Beat). Her eşte tohum 5 ile 1.400 kare, 1.399 aralık var. 6 kontrol koşulu × 6 çizelge için sürüm başına 50.364 eşleşmiş aralık üretildi. İki sürümün CSV dosyaları ve karar anları ayrıca gözlenen tekrarın CSV dosyası birebir aynı. Her birinin SHA-256 değeri `8282d2dbbe8f16bcf0dbeb5c41016d7b988e8e3a00ac918f547c0a513b757d2b`. Aynı girdi tekrarları ek kapsam sayılmadı.

[Model](../../../tests/latency219.cpp#L335-L345) aralığı ardışık generated değerlerinden hesaplıyor. İlk 1.000 karede NR yükü 16,5 ms. Kare 1000'de 24,5 ms, kare 1100'de tekrar 16,5 ms seçiliyor. İki geçişte de istemci maliyetine 350 ms ekleniyor. Aşağıdaki değerler ms cinsindendir.

| Çizelge | İlk duraklama farkı, 999 | Geç başlatma kapalı, 1099 | Açık, 1099 | Fark | Early() |
|---|---:|---:|---:|---:|---:|
| Paralel | 22,42 | 325,42 | 332,00 | 6,58 | 6,565 |
| Yarı yarıya | 24,40 | 325,90 | 332,90 | 7,00 | 6,990 |
| Önce çizim | 25,04 | 325,14 | 332,14 | 7,00 | 6,988 |
| 4 ms dilimler | 22,54 | 324,64 | 331,64 | 7,00 | 7,000 |
| 8 ms dilimler | 15,38 | 324,64 | 331,64 | 7,00 | 7,000 |
| NR bittikten sonra | 0 | 322,00 | 322,00 | 0 | 0 |

**Açıklama**

[LetGo](../../../tools/dx9-x86/bridge.h#L1305-L1356) bir sonraki kareye ilişkin kararı önceki teslim sırasında verir. [Modelde de](../../../tests/latency219.cpp#L227-L253) 1099'uncu teslimde ilk beş çizelgede durum probe. Erken deneme süresi, beklenmedik ikinci duraklama başlamadan önce uygulanmış olur. 1100'üncü teslimde geçen 360,36–360,78 ms, 250 ms eşiğini aşar. [Gap](../../../tools/dx9-x86/Latency219.h#L68-L89) bir sonraki karar için ölçüm penceresini temizler. İlk beş çizelgede durum window, Early ve After sıfır. Son çizelgede tight nedeniyle bekleme zaten kapalıdır. Benzetimin zaman adımı 0,02 ms, uyanma sapması da model girdisidir.

**Kontroller**

Aynı yük değişiminde ikinci mola kaldırıldığında 1099 farkı altı çizelgede de 0. İki mola korunup NR maliyeti sabitlendiğinde ilk beşinde 5,04–5,58 ms. Molalar kaldırılıp yalnız maliyet değişince 1099'da artış yok. Yalnız ikinci mola korununca ilk beşinde 29,68–36,10 ms. Bu durumda ilk molada pencere temizlenmemiştir. Özgün test i ≥ 1001 için 1,5 ms üzerindeki farkları sayıyor. Bu yüzden ilk duraklamayı içeren 999 aralığı raporun dışındaydı. Aynı boyutlu tek 300 ms mola kontrolü de 999'da 15,38–25,04 ms fark gösteriyor, özgün pencere içinde 0 olay veriyor. Bu çizelgeler fiziksel alana ilişkin hata eşiği oluşturmaz.

Tam Git geçmişi ve yeni bir çıktı yolu ile tekrar komutu aşağıdadır. Teşhis için geçici kopyada yalnız kararlar yazdırılır. Ürün kodu, zamanlama veya eşik değiştirilmez.

~~~bash
python3 -IB tests/lemmylevni2/cod2_latency_audit222.py --out "$(mktemp -d)/cikti"
~~~

`222.csv` ve `221.csv` aralıkları, `222-trace-state.csv` 144 karar kaydını içerir. [Denetim betiği](../../../tests/lemmylevni2/cod2_latency_audit222.py) ve [C++ tekrarı](../../../tests/cod2_latency_audit222.cpp) yalnız bu karşılaştırmaya aittir.

## Dağıtılan ZIP ile gerçekleşen Windows tekrarları

[İlk, değişmeyen okuyucuyla tekrar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52566389300/job/162646684849) iki istemci için de geçti. Classic PID 2432, Ex 6000. P95/P99 sırasıyla 258.339/298.433 ve 257.912/283.595 µs. Bunlar WARP istemcisinin sunum çağrı süreleridir. İlk yayın işinin başarısızlığı korunuyor.

[Okuyucu düzeltmesiyle üç ayrı makine işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52566828320) Windows PowerShell 5.1, imza denetimli WARP 1.0.23, x86 istemci, x64 yardımcı, 12 tur, aşama başına 8 kare, NR ve FG kapalı. Her modda 3/3, toplam 648 yüzey nesli ve 5.184 ölçülen kare. Son ACK sayıları ısınmayla classic 866, Ex 867. Örneklenen yardımcı Present 1 ve 600, HRESULT 0. Her kare için ayrıca sunum günlüğü yazılmıyor. İki süreç kimliği ve kodları, nesil, boyut, biçim, taşıma, ACK, eksiksiz son satır ve kalan süreç sayısı denetlendi. 6 istemci ve 6 yardımcı çıkış kodu 0, saptanan artık süreç 0. [72 zaman damgalı olay](dx9.jsonl).

İstemci çıktıktan sonraki tek okuma yoklamasında classic 0/3, Ex 1/3 kez dosya açılamadı. [İkinci işte](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52566828320/job/162648226329) Ex istemcisi 3480 ve yardımcısı 3340 için 16.49.44 UTC saniyesindeki olaylar aşağıdadır.

| Olay | Saniyenin kesri |
|---|---:|
| Son onay | 0,1383454 |
| İstemci kapanışına giriş | 0,7517452 |
| Erken yoklama, dosya açılamadı | 0,9005495 |
| Windows istemci çıkış zamanı | 0,9019370 |
| Windows yardımcı çıkış zamanı | 0,9052843 |
| Tek sahipli yardımcı kaydı okundu | 0,9746064 |

Okuma yoklaması kodda istemcinin WaitForExit çağrısından sonradır. UtcNow örneği ile Windows ExitTime arasında yaklaşık 1,4 ms ters görünüm var. Ayrı saat okumalarından milisaniye altı nedensellik çıkarılmadı. Son doğrulama 16.49.45,0058707. İlk olayın da aynı kilit sahibinden kaynaklandığını kanıtlayan işletim sistemi izi yok. İstemci geçerli süre içinde bitmiş, yardımcıya ait logun erken okunması aynı sürümde yeniden görülmüştür. Zaman aşımı testi, geç kapanma ve sürekli kilit ayrı negatif kontrollerdir. Kaynak anlık görüntüleri [ayrı çalışmada](UZUN.md).

### İlk onay ile sunumun ayrılması

[İlk ACK](dx9-ack.tsv) ve [sunum süresi](dx9-sure.tsv) ayrı ölçümlerdir. 648 aşamanın classic tarafında 324 bellek, Ex tarafında 324 paylaşılan doku aktarımı görüldü. İki modda da her biri için boyutu değişen 216/216 aşamada ilk ACK 100 ms'yi aştı. Boyutu değişmeyen 105 aşama ve 3 ilk açılışta aşım yok. Classic en yüksek 351.637 µs, Ex 474.478 µs. 864 sunumdan 72'si her tam denemede 100 ms üstündeydi. Bu, sınamadaki sürekli çözünürlük değişiminde ölçüldü. WARP üzerinde ilk onay beklemesi, NR sonucu, gerçek kartta oyun takılması ve fiziksel ekrana ulaşma birbirinden farklıdır.

[Ölçüm sınırı](../../../tests/installed222/cod2_reset222.cpp#L176-L257). Reset ayrı ölçülür. Classic için ilk Present, Ex için genellikle bir sonraki Present dönüşünde ilk ACK görülebilir. [Köprü hazırlığı](../../../tools/dx9-x86/bridge.h#L1118-L1168) ve [yardımcıdaki yeniden boyutlandırma](../../../tools/dx9-x86/host.cpp#L265-L301) sırasında yüzey boyut veya tel biçimi değişirse ResizeBuffers çağrısı yapılır. [Sunum ve kopya tamamlanması](../../../tools/dx9-x86/host.cpp#L331-L368) da aynı ilk onay süresini etkiler. Her yenilemede zorunlu 200 ms süren sabit bir bekleme bulunmadı. Hangi alt çağrının ne kadar sürdüğü ayrı izlenmedi. İşin toplam süresiyle tek bir Present süresinin farkı önemli. Örneğin son ACK ile kapanış isteği arasında yeni bir Present olmadan 602–995 ms geçti. Bu sırada test çıktı yazıp süreleri sıralıyor. Bu aralığın nedeni ayrıca ölçülmedi.

## Eş kurulumlarda yüzey ve oturum karşılaştırması

[2.1.22](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569392375) ile [2.1.21](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52572532076) aynı x86 test programını ve WARP sürümünü kullandı. 2.1.21 ZIP özeti `c210936074d3862b5467ac905cf892b50c9c170ef94438c749040bacc885feea`. Modeller ve kare üretimi sınamadan çıkarıldı. İki koşu da aşağıdaki ek denemeler yüzünden kırmızı. İkisinde de ilk adım olan classic ve Ex 12×8 sınaması üçer kez geçti.

[1.296 aşamanın sonuçları](dx9-boyut.csv). İki sürümün her birinde boyut değişimlerinin 432/432'sinde ilk ACK 100 ms üzerindeydi. Aynı boyuttaki 210/210 aşamada bu sınır aşılmadı. Altı ilk açılışta 2.1.21'de 0, 2.1.22'de 2 classic aşaması aştı. Ayrı ilk üç tekrarda bu açılış davranışı görülmemişti. Boyut değişimindeki classic/Ex medyan ilk ACK değerleri 2.1.21 için 211,973/241,708 ms ve 2.1.22 için 226,795/254,495 ms. Bunlar bağımsız makinelerin WARP dağılımları. Ağ çalışma süresi, oyun takılması, P99 FPS farkı veya ürün gerilemesi sonucuna yetmez.

**DX9-SON-01 · Eksik kanıt, N dışı.** 2.1.22'nin 30 kısa oturumu tam, 2.1.21'in başlatılan 27 kısa oturumunun 25'i tam. Üç eski deneme hata nedeniyle başlatılamadı. [Classic](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52572532076/job/162668103521) 3760/3148 ve [Ex](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52572532076/job/162668103966) 3548/1440 için dokuz aşama ve 36 karelik PASS sonrasında iki işlem de 0 ile bitti, artık süreç 0, erken okuma başarısız oldu. Dosya daha sonra açıldı, ancak “pipe closed or malformed request” ardından “host leaving” bildirimi gelmedi. [Windows doğrulayıcısı](../../../tests/lemmylevni2/cod2_reader222.ps1#L130-L142) iki eksik kaydı da reddetti. Kapanışın iş nesnesiyle kesilmiş olması mümkündür. Nedeni kesinleştiren işletim sistemi izi yok. Süreçlerin kilitli kaldığını veya hatasız kapandığını varsaymadık.

[Çevrimdışı tekrar](dx9-okuma.csv) için Actions'ta tamamı görünen 55 kısa vekil ve yardımcı çiftinin zaman damgalı satırları, testin günlüğe bastığı sırada alındı. Her birinde 18 nesil ve bir Present satırı işlendi, dokuz nesil iki uçta eşleşti, alarm 0. İki eksik kaydın ayrı incelemesinde yardımcı satır 14 için OT90 ve çıkış 2 alındı. Bunlar Actions metninin yeniden okunmasıdır. Asıl dosyaların bayt bütünlüğü Windows'ta işlem bittiğinde denetlendi. Özel oyun günlükleri kullanılmadı.

**DX9-SURE-01 · P3 test süresi, N dışında.** İlk ek denemelerin üç güncel classic işleminde ve bu aşamaya varan bir eski classic işleminde 450 sn doldu. Ex'e geçilemedi. İlk işlerde kesilme anında kaç tur tamamlandığı bilinmiyor. Bu test süre sınırı yalnız kare sayısını gözetiyordu. [4472a10a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4472a10a) sonrasında yalnız 100 turluk sayaçlı sınamada dokuz yenilemeye göre sonlu süre bütçesi, 120 sn ilerleme sınırı ve kısmi sayaçları saklama eklendi. Standart test, yardımcıya 10 sn, kayda 5 sn sınırları ve tam kanıt şartları aynı. [Çift sürüm tekrarı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52573237825) 6/6 Windows köprü işi, okuyucu ve aygıt işlerini geçti. Bu tekrarda 6 classic işlemin 5'i gerçekten 450 sn'den uzun sürdü. Süre aşımının kendisi kalıcı ürün kilitlenmesini göstermiyor.

[85 oturum kaydı](dx9-oturum.csv) yukarıdaki iki ek koşuyu ve çift sürüm tekrarını kapsar. 79 tam, 4 süre aşımı, 2 yarım kapanış. Boş hücre ölçüm eksikliği, probe=0 erken yoklamada dosya açılamadığı anlamındadır. 2.1.22'de her modda 3 standart, 15 kısa, 3 uzun olmak üzere en az 21 doğrulanmış ayrı başlangıç ve kapanış var. Önceki d6fe82a0 koşusundaki 4448c4ee okuyucu tekrarları bu sayıya dahil edilmedi. [100 turluk süreç sayaçları](UZUN.md#dx9-istemci-ve-yardımcı).
