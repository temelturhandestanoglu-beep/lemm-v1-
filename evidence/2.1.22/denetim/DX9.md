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
