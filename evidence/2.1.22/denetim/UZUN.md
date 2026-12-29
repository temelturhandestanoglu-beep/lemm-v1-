# Gerçek süreli yük ve süreç sayaçları

## Deneyin kapsamı

[Windows Server 2022 üzerinde tek süreçli D3D12](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568509565) • [akış](../../../.github/workflows/uzun222.yml) • [program](../../../tests/installed222/uzun222.cpp#L33-L83) • [çevrimdışı çözümleme](../../../tools/uzun222.py).

Her Windows işinde bir x64 test süreci var. Kontrol System32 üzerinden, diğer kol özgün SHA-256 ile doğrulanan kurulumdaki dxgi.dll üzerinden açıldı. Kurulu kopyanın DLL özeti paketteki OptiScaler.dll ile eşleştirildi. [Play12](../../../tests/acilis217.cpp#L278-L365) yazılımsal WARP bağdaştırıcısında temizleme, kaynak durumu değişimi, komut kuyruğu, Present ve fence kullanıyor. İlk kurulumda [kurucu](../../../tools/install-amd-presr.ps1#L721-L723) son görüntüde NR istiyor. FrameGen kapalı. Çözünürlük yükseltme veya fiziksel görüntüleme yapılmıyor. Başarılı model çıkarımı sayılamaz. Başlatma değeri kitaplık yüklendikten sonra pencere, aygıt ve yüzey hazırlığına ait. Oyun açılışı veya ilk ağ derlemesi süresi ölçülmedi.

İlk düzen 1920×1080, en az 10 sn aralık. Değişken düzende A 1920×1080, B 2560×1440, her biri en az 7,5 sn. Düzenli karşılaştırma noktalarında komut kuyruğuna işaret konup tamamlanması bekleniyor ve aygıt kaybı denetleniyor. Son A karesi ayrıca gönderilip bekleniyor. Kurulu kopyanın kapanışında kanca hataları da aranıyor. Her iş ayrı bir sanal makinede olduğundan kare sayılarını hız karşılaştırması için kullanmadık.

Ölçülen değerler Windows özel işlem belleği (PrivateUsage), tanıtıcılar ve iş parçacıkları. İlk 120 saniye ısınmaya, son anlık A örneği kapanışa ayrıldı. Aynı genişliğin ısınma sonrası ilk ve son düzenli örnekleri arasındaki fark süreye veya döngü sayısına bölündü. Eğim için ayrıca tüm örnek çiftlerinin medyanı kullanıldı. Tepeden son değere düşüş belirli bir tahsisin bırakıldığını ispatlamaz. [Sınıflandırma, fiziksel kart komutları ve sınırlar](KAYNAK.md#uzun-warp-kayıtlarını-okuma). JSON içindeki SHA-256 yalnız Actions çıktı akışının UTC önekli READY–PASS bölümüne aittir. İş çıktısındaki PowerShell dosyası UTF-16 olabildiğinden bayt özeti farklı olabilir.

## Değişken yük, ilk ölçüm

[İlk modsuz süreç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568509565/job/162654080524) ve [ilk 2.1.22 kurulumu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568509565/job/162654080491). [Tüm zaman serisi](variable/uzun.csv), [özet](variable/uzun-ozet.csv), [oturum ve eşikler](variable/uzun.json). İki Windows işinin çıkışı 0. Çözümleyicinin çıkışı 2, beş sayaç serisinde karar belirsiz. Belirsizlikler başarı sayılmadı.

| Kol | Başlatma ms | Yük sn | Frame çağrısı | A→B→A | Örnek | En uzun örnek aralığı ms |
|---|---:|---:|---:|---:|---:|---:|
| Modsuz | 94 | 1.801,562 | 1.177.022 | 120 | 241 | 7.516 |
| 2.1.22 | 187 | 1.801,063 | 4.643 | 115 | 231 | 8.172 |

| Kol ve genişlik | Isınma sonrası N | Özel MiB ilk / tepe / son | Net MiB | MiB/dk | MiB/dönüş | Tanıtıcı ilk → son | İş parçacığı ilk → son |
|---|---:|---|---:|---:|---:|---:|---:|
| Modsuz 1920 | 112 | 27,586 / 27,586 / 27,539 | −0,047 | −0,00169 | −0,00042 | 270 → 266 | 7 → 5 |
| Modsuz 2560 | 113 | 46,117 / 46,117 / 46,070 | −0,047 | −0,00167 | −0,00042 | 270 → 266 | 7 → 5 |
| 2.1.22 1920 | 107 | 114,207 / 114,207 / 114,086 | −0,121 | −0,00437 | −0,00114 | 455 → 451 | 12 → 9 |
| 2.1.22 2560 | 108 | 168,066 / 168,066 / 167,926 | −0,141 | −0,00503 | −0,00131 | 455 → 451 | 12 → 9 |

Kontrol belleği her iki boyutta 0,055 MiB aralıkta dalgalandı. Kurulu 1920 serisinde dört çeyrek medyanı sırasıyla 114,082 / 114,086 / 114,098 / 114,092 MiB. Kontrol belleğinde ve iş parçacıklarında iki çözünürlükte de sondaki kısa dalgalanma katı plato koşulunu geçmedi. İki yarıda kalıcı büyüme alarmı çıkmadı. Oturum sonundaki son tek A örneği B'den 109 ms ve 0 ms sonra, sırasıyla 167,262 ve 46,035 MiB idi. Henüz A yükü tekrar yerleşmediği için B boyutuna yakın bu noktaları düzenli A ile birleştirmedik. Süreç çıkışıyla bellek boşalsa bile oturum içi kaçak dışlanmış olmaz.

**WARP-01 · tekrar gerektiren süre farkı, N dışında.** İlk iki ölçüm aralığında 2.1.22 için A/B 23 ve 16, kontrolde 6.211 ve 3.534 çağrı vardı. Fark baştan görülüyor. Tek çağrıda [bir Present](../../../tests/acilis217.cpp#L327-L351) var. Başarı veren durum kodu görünür sunum veya yeni üretilen kare garantisi vermez. Aynı 7,5 sn hedefi içinde boyut değişimi, döngü sonu ve kuyruk beklemesi de var.

İki sürümde de [son görüntüye giriş](../../../OptiScaler/menu/menu_overlay_dx.cpp#L955-L975) sonrasında [görüntü kopyası ve hareket hazırlığı](../../../OptiScaler/dlssnr/amd/PresentExperimental.h#L1286-L1318) ağ sonucundan önce gelebilir. [Komut listesi](../../../OptiScaler/dlssnr/amd/PresentExperimental.h#L1850-L1855) boş dönen ağda da iş içerebilir. [Uygun Vulkan aygıtı](../../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp#L883-L899) ve etkin ağ kanıtı gerekir. [D3D12 kancaları](../../../OptiScaler/hooks/D3D12_Hooks.cpp#L2377-L2383) Microsoft yazılım bağdaştırıcısı için ayrı davranabilir. Toplam süre içinden tek bir fonksiyona maliyet atanmadı.

**WARP-TEST-01 · P3, N dışında.** [İlk kapalı denemede](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574606862/job/162675337460) ve [önceki sürümde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574606862/job/162675337333) ölçüm başlamadı. Betik yalnız bitişik eşittir işaretini bekliyordu. [Kurucu](../../../tools/install-amd-presr.ps1#L620-L636) anahtarı boşlukla da yazabilir. Başlatma önkoşulu ile ardından örnek yükleme adımı başarısız oldu. [8513c4bc](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8513c4bc) öncesinde tek açık anahtarı, sonrasında kapalı değeri denetliyor. Yalnız izole test INI kopyası değişir.

## DX9 istemci ve yardımcı

[Altı bağımsız Windows işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52573237825) aynı WARP 1.0.23 ile iki özgün ZIP üzerinde geçti. Her sürüm için 3 classic ve 3 Ex sürecinde 100’er dönüş, toplam 5.400 aşama ve 16.200 ölçülen kare. Her mod ve sürüm için ayrı 3 x86 uygulama ve 3 x64 yardımcı başlangıcı, kapanışı ve son ACK denetlendi. [Aşama dizisi](../../../tests/installed222/cod2_reset222.cpp#L68-L75) 1024×768 ile başlar. 1920×1080 ve 2560×1440 dahil dokuz yüzeyden sonra A'ya döner. NR ve FG kapalıdır. 2.1.22'de 100 turun duvar süresi classic için 405,86–605,38 sn ve Ex için 441,12–624,11 sn. Her kurulu sürümdeki 6 uzun süreçte de 2.700 Present çağrısının 600'ü 100 ms'yi geçti. [İlk onay ve kapanış ayrıntıları](DX9.md).

[2.424 ayrı ölçüm](dx9-ornek.csv) • [süreç, kip ve metrik başına özet](dx9-kaynak.csv). [Sayaç](../../../tests/installed222/dx9_resources222.h), x86 uygulamanın kendisi ve üst süreç kimliğiyle bulduğu tek yardımcının değerlerini ayrı okur. PowerShell aynı PID'leri ve test dizinini doğrular. QPC mikrosaniyesi kullanılır. Özel bellek alanı x86 gözlemcisinin SIZE_T genişliği ile sınırlıdır. Bu örneklerde raporlanan değerler 4 GiB altında, daha büyük bir sürece genellenemez. Ölçüm birimi Windows özel işlem belleği, VRAM veya ayrı nesne boyutları bu sayıya dahil edilerek ikinci kez toplanmadı.

Süreç başına 101 örnek. İlk değer ısınmadaki A, ölçüm aralığı 10–100. dönüşler, 91 örnek ve 90 fark. Bu ısınma ayrımı inceleme için seçildi. Önceki ACK alınıp Reset tamamlanmış olsa bile GPU kuyruğunun tamamı ve sürücü içi önbellekler için boşalma kanıtı yok. Her satırın tepe, son, bırakılan miktar, net ve zaman eğimi CSV'dedir. Aşağıdakiler üç süreç arasındaki en düşük ve en yüksek değerlerdir.

| 2.1.22 | Net özel MiB | MiB/dk | MiB/dönüş | Tanıtıcı farkı | İş parçacığı farkı |
|---|---:|---:|---:|---:|---:|
| Classic x86 | −0,0156 … +0,0586 | −0,0026 … +0,0065 | −0,0002 … +0,0007 | −3 | −2 … 0 |
| Classic x64 | −33,746 … +20,617 | −5,578 … +2,281 | −0,375 … +0,229 | −38 … −34 | −4 … −2 |
| Ex x86 | −0,0742 … +0,0039 | −0,0113 … +0,0004 | −0,00082 … +0,00004 | −3 | −1 … 0 |
| Ex x64 | −20,379 … +11,938 | −2,190 … +1,813 | −0,226 … +0,133 | −36 … −6 | −3 … +2 |

**DX9-RAM-01 · x64 Ex için izleme, N dışında.** Tüm örnek çiftlerinin medyan eğimi 2.1.22 Ex yardımcısında üç ayrı süreçte de pozitif (+0,304 / +1,250 / +2,413 MiB/dk). 2.1.21'de de +0,571 … +0,816. Buna karşılık 2.1.22'de 10–100. dönüş neti birinde azaldı, ikisinde arttı. Süreç içi aralık 76,38–97,63 MiB, önceki sürümde 76,05–99,10 MiB. Önceki üç Ex işleminde net −24,383 … +49,711 MiB. Tanıtıcılar her güncel işlemde azaldı. Bu dalgalanma içinde zayıf eğilimin nedeni belirlenemedi. **Şüpheli**, tekrarlayan kayıp sahiplik veya sınırsız büyüme doğrulanmadı. İstemcide ve classic yardımcısında aynı yönlü kalıcı artış gözlenmedi. Eski sürümle karşılaştırma, bir modsuz yardımcı kontrolünün yerini tutamaz. Gerçek oyunun grafik aygıtı ve paylaşılan doku defteri ölçülemedi. [Adres tablosu şüphesi](KOPRU.md) x86 tarafında ve ayrı bir bulgu.

## Değişken yük, bütün tekrarlar ve NR kontrolü

Aynı programın [ek değişken yük koşusu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574606862) ve [NR kapalı iki tekrarı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574928052) ile karşılaştırma tamamlandı. [11 sürecin kimlikleri ve süreleri](degisken-kosular.csv), [2.603 zaman noktası](degisken-olcum.csv), [66 sayaç sonucu](degisken-ozet.csv). Bu toplam ilk iki süreci içeriyor. Denetim programının yükü aynı kaldı. Aynı tekrar numaralı modsuz seri gözlenen doğal aralık için referans alındı. Eşleştirme farklı makinelerdeki işlemci, zamanlayıcı ve önbellek farklarını kaldırmaz.

| Kurulum ve seçim | Süreç | Frame çağrıları | A→B→A | Özel RAM sonucu |
|---|---:|---|---|---|
| Modsuz | 3 | 1.177.022 / 2.051.663 / 1.282.251 | 120 / 120 / 120 | Artış alarmı yok. Aynı boyutta kontrol aralığı 0,055–0,082 MiB. |
| 2.1.22, ilk kurulum | 3 | 4.643 / 7.532 / 5.938 | 115 / 117 / 116 | 1/3 süreçte iki boyutta da şüpheli. |
| 2.1.21, ilk kurulum | 3 | 4.998 / 4.887 / 5.120 | 116 / 115 / 117 | 2/3 süreçte iki boyutta da şüpheli. |
| [2.1.22, NR kapalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574928052/job/162676488247) | 1 | 1.396.833 | 120 | İki boyutta da −0,129 MiB. |
| [2.1.21, NR kapalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574928052/job/162676488806) | 1 | 1.800.064 | 120 | İki boyutta da −0,098 MiB. |

**WARP-RAM-01 · şüpheli, N dışında.** [İkinci güncel süreç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574606862/job/162675337465) 1920 için 114,500 → 115,527 tepe → 115,512 MiB, net +1,012 MiB, +0,03667 MiB/dk ve +0,00937 MiB/dönüş. 2560 için 168,156 → 169,383 tepe → 169,367 MiB, net +1,211 MiB, +0,04349 MiB/dk ve +0,01111 MiB/dönüş. İki boyut aynı anda toplanamaz. Her ikisinde de ısınmadan sonraki çeyrek medyanları yükseliyor. [Üçüncü güncel süreçte](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574606862/job/162675337240) net +0,887 / +0,852 MiB, ancak artış iki yarıda da sürdürülemedi. Önceki sürümde de aynı uyarı var. Her kurulumda üç temiz süreç karşılaştırıldı. 66 seri içinde 49'unda bu koşullarda sürekli artış gözlenmedi, 11'inde durum belirsiz ve 6'sı şüpheli. Altı işaretin tamamı özel bellek serileri. Sayılar farklı kök neden sayısı değildir. Ölçümler [Snapshot](../../../tests/installed222/uzun222.cpp#L10-L33) işlemine ait. Hangi sahibi veya tahsisi izlemek gerektiği bu sayaçtan çıkmıyor. Kalıcı kaçak veya sürüm gerilemesi doğrulanamadı. Öneri, aynı tekrarların gerçek aygıtta sahiplik, ortak heap, bütçe ve iş tamamlanma kaydıyla eşleştirilmesi.

**WARP-01 sonucu.** İki temiz kurulumun da NR kapalı kopyaları başlangıçta tek `DlssNr.Enabled=true` anahtarı taşıyordu. Yalnız bu değer kapatıldı. FG kapalı, `PresentWithoutUpscaler` açık, sağlayıcı Mochizuki. İki sürümdeki NR kapalı kontrolü modsuz dağılıma geri geldi. Bu, WARP altında talep edilen NR yolu ile belirgin ilişki gösteriyor. NR'yi kapatmak bir ürün düzeltmesi olarak kullanılmadı.

Ek kurulu işlerde yalnız etiket sayıları toplandı. [Örnek](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574606862/job/162675337465). Beş temiz kurulumun her birinde 59 LemmyFrame213, iki açıkça kapatılmış kopyada 0. Her birinde 22 uyarı, bir “fallback” metni, sıfır aranan hata işareti bulundu. Uyarı ve geri dönüş metinlerinin nedenleri bu toplamdan belirlenemedi. `mochizuki_nr.log` ve `amd_bridge.log` aranan dizinde yok, başarılı model ve üretilen kare doğrulaması yapılamadı. WARP ortamı fiziksel RDNA kartı koşullarını karşılamıyor. Gözlenen ayrım, destekli bir sistemde kullanıcı takılmasının tekrarı sayılamaz.

## 120 dakika sabit yük

[Kontrol](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568509565/job/162654080291) ve [kurulu 2.1.22](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568509565/job/162654080021) tek süreçte 1920×1080 sabit yük hedefini tamamladı. Çıkışlar 0, [çözümleme](steady/uzun.json) 0. [1.428 zaman noktası](steady/uzun.csv) ve [ölçüm özeti](steady/uzun-ozet.csv). Ham örneklerin Actions çıktı kimlikleri sırasıyla 18173682644 ve 18174606893.

| Durum | Başlatma ms | Yük sn | Frame çağrısı | Örnek | En uzun örnek aralığı ms |
|---|---:|---:|---:|---:|---:|
| Modsuz | 453 | 7.200,000 | 4.409.550 | 720 | 10.016 |
| 2.1.22 temiz kurulum | 781 | 7.200,360 | 24.214 | 708 | 10.313 |

| Kol | İlk ölçülen / tüm tepe MiB | Isınma sonrası N | Düzenli ilk / tepe / son MiB | Tepeden düşüş | Net MiB | MiB/dk | Tanıtıcı | İş parçacığı |
|---|---|---:|---|---:|---:|---:|---|---|
| Modsuz | 27,598 / 27,598 | 708 | 27,570 / 27,574 / 27,543 | 0,031 | −0,027 | −0,00023 | 270 → 266 | 7 → 5 |
| 2.1.22 | 118,879 / 118,879 | 696 | 118,801 / 118,801 / 118,699 | 0,102 | −0,102 | −0,00086 | 449 → 436 | 12 → 9 |

Yük süreleri Windows tekdüze zamanıyla başlatma sonrasını kapsar. READY satırı ilk örnekle birlikte yazıldığı için yalnız Actions zaman damgaları çıkarılırsa yaklaşık 10 sn eksik görünür. Dört çeyreğin kurulu bellek medyanı 118,699 MiB, kontrolün doğal aralığı 0,043 MiB. Altı serinin tamamında bu koşullarda sürekli artış gözlenmedi. Sabit boyutta dönüş başına hız tanımlı değil. Süre hedefi ve son kuyruk denetimi tamamlandığı için duruldu. Bu sonuç değişken yükteki ayrı şüpheyi kapatmaz.
