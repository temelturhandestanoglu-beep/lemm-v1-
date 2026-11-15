# Lemmylevni — proje hafızası

## Devam noktası: 1.6.1 tam ana paket

Kayıt tarihi: 2026-11-15. Kullanıcının Notion ve GitHub'a proje hafızası olarak kaydetme isteği üzerine hazırlanmıştır.

Son teslim **Lemmylevni 1.6.1 tam ana paket**tir. Ana hedef, Black Flag'in x86 DXGI host yolunda F5 hareket motoru kullanılırken hem ANR FG hem XeFG/XeMFG tarafında bildirilen 120 → 60–70 FPS düşüşünü araştırmak ve saptanan ortak kod hatalarını düzeltmektir.

**Doğrulanan sonuç:** iki FG'ye taşınan ortak F5 geçmiş sıfırlama regresyonu üretim kodundan çıkarılan testte yeniden üretildi ve giderildi.  
**Açık kalan sonuç:** kullanıcının fiziksel ekran kartında gerçek oyun FPS'si ölçülmedi. Sabit 120 FPS, yüzde 1 düşük FPS, giriş gecikmesi, ekrana ulaşan gerçek kare sayısı ve ghosting başarısı doğrulanmış sayılmaz.

### Kalıcı teslim ve kayıt bağlantıları

- [1.6.1 ana paket ZIP](https://chatgpt.com/library?file_id=libfile_fde3_f-c1691214f84c8191b49cf6f5a3f7ead0_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal)
- [1.6.1 ayrıntılı test raporu](https://chatgpt.com/library?file_id=libfile_fde3_f-0981087245fc819180e9962fa165f7fa_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal)
- [Notion — Proje hafızası ve ana arşiv](https://app.notion.com/p/414ce7dda3a881f1a7e3f615d6df4925)

ZIP iki üst klasör içerir: `Lemmylevni-1.6.1` ana kurulum ve `Dogrulama-1.6.1` test kanıtları/kaynak farkı. Geçici sandbox yollarını kalıcı indirme adresi sayma; yukarıdaki kayıtları kullan.

## Teslim kimlikleri

| Öğe | Değer |
| --- | --- |
| Ürün sürümü | 1.6.1 |
| Derlenen kaynak commit'i | `a554452c33ac4dd804044c3d55a72f2ed1c43239` |
| Derlenen kaynak ağacı | `0a7427c4851a564106debb3b6d8120dfb516122a` |
| ZIP adı | `Lemmylevni-1.6.1-Ana-Paket.zip` |
| ZIP boyutu | 296.472.587 bayt |
| ZIP SHA-256 | `39c0fc4af209a08205e3fe01a48a324570357f98718eb61ca5c980a0a03458ec` |
| Test raporu SHA-256 | `fcac5d6e1cad9deab5ab2282c8311303b20f8fc51c5e2fbd79bfd083109bcc0d` |
| Çekirdek DLL SHA-256 | `02c587bb4ebc0f4becb1702a385fe16ba74340a8874c08b642ccafe28a1c4c6e` |
| x86 DXGI proxy SHA-256 | `66ce7d9582bdd9bae91839f04fd3552776639867eb66c85c387d8833b093eba5` |

Bu sayfanın GitHub commit'i bir dokümantasyon kaydıdır. Yukarıdaki kaynak commit'i, teslim edilen derlemenin ayrı kimliğidir. Bu kayıt hazırlanırken GitHub API'si `a554452c33ac4dd804044c3d55a72f2ed1c43239` için commit bulamadı. Ana paketin üretim kaynaklarının veya ikili dosyalarının GitHub'a yüklenmiş olduğunu bu belgeye bakarak varsayma.

## 1.6.1 değişiklikleri

### Ortak F5 sürekliliği

Kılavuz kalite uyarısı ile FG geçmişinin gerçekten geçersizleşmesi ayrıldı. Dar DXGI host yolunda kaynak, nesil/epoch, boyut, fence, ardışık kare kimliği ve geçerli hareket gönderimiyle süreklilik kanıtlanınca geçmiş korunur. Gerçek sahne kesmesi, kaynak değişimi, eksik/geçersiz hareket, eski/gelecek kare ve kanıtlanmamış gönderim hâlâ sıfırlanır. Hedef dışı nonhost politika korunur. F5 shader aritmetiği değiştirilmedi.

10 ısınma karesinden sonra sayılan, her beş karede bir yumuşak düşük güven uyarısı içeren 600 kaynak karelik tekrarda:

| Gerçek üretim yolu | Reset işaretli kare | Resetlenmeyen kare |
| --- | ---: | ---: |
| Eski 1.5.6 kontrolü | 0 | 600 |
| Düzeltme öncesi 1.6.0 ortak host yolu | 360 | 240 |
| 1.6.1 ANR FG host yolu | 0 | 600 |
| 1.6.1 XeFG host yolu | 0 | 600 |

Sabit 30 kaynak FPS ve dört kat üretim varsayımı altında yüzde 60 reset, 120 yerine 66 FPS üretebilen koşullu bir mekanizmayı açıklar. Bu hesap ve tablo **oyun FPS ölçümü değildir**. Eski karşılaştırma kaynakları `05abee7494090103347efba5734f842704eb3d91` ve `97eb6b78cc574204874f2310f0e4f7d8e6e2e11f`; son sonuç gerçek final 1.6.1 kaynaklarına bağlıdır.

### XeFG/XeLL beklemesi

Pipelined x86 DXGI hostunda atlanan beklemenin kare kimliği işlenmiş olarak kaydedilir; sonraki SIMULATION_START aynı kare için SDK beklemesini yeniden eklemez. Açık FPS sınırları, TV sahipliği ve hedef dışı yollar korunur. INI okuma işlevi bir kez dinamik çözülür; bulunamazsa normal bekleme yolu kullanılır. Yeni statik private-profile API-set import bağımlılığı kaldırılmıştır.

### ANR kaynak yaşam döngüsü

Kısa kılavuz kaybında kaynaklar korunarak üretim duraklar. Devam için güncel etiketler, sabitler ve token kabul edilmelidir. Uzun kesinti, sağlayıcı değişimi ve kapanışta emeklilik doğrulanır. Başarısız SDK kapatma veya GPU tamamlanma kanıtında belirsiz kareye teslim onayı verilmez. Bu testlerde SDK/GPU sınırları kontrollü nesnelerle temsil edilmiştir.

### Köprü, tanı ve Türkçe

x86 DXGI proxy güncel MSAA derinlik örneği seçimi kaynağından yeniden derlendi. Kılavuz/NR GPU süreleri mevcut tamamlanmış sorgular üzerinden ayrılabilir; ölçülmeyen FG süresi sıfır gösterilmez. Kurucu telemetri tercihine zorla müdahale etmez. Mevcut 2717 Türkçe katalog girdisi korunarak kanonik kayıt ve kapsam eksikleri tamamlandı.

## Son doğrulama kanıtları

| Alan | Sonuç |
| --- | --- |
| Geniş regresyon | Final commit'te 198 benzersiz test/derleme komutu; 198 geçti, kaynak değişmedi |
| F5 | 33 durum × 2 rota × 2 sağlayıcı = 132 koşu; 136 kontrol geçti |
| XeLL | 23 durum; hedefte 1200 karede 0 SDK sleep ve 2400 işaretçi |
| Shader | SwiftShader yazılım Vulkan; 906 pozitif dispatch, 157.760.468 piksel; üç bozuk kontrol yakalandı |
| Çekirdek derlemesi | 276 üretim çeviri birimi temiz Windows hedefli derleme; 1357 export ve 72 normal + 5 delay import modülü/sembolleri baseline ile eşleşti |
| x86 DXGI | 20 kaynak girdisi, 21 export, dört stdcall sözleşmesi; 552 MSAA scalar düzeni ve ayrı HLSL→SPIR-V kontrolü |
| Tam kurucu | 16/16 vaka; 43 gerçek PowerShell komutu: 33 normal başarı, 10 beklenen payload reddi |
| Paket | 1711 manifest dosyası, 1169 runtime rotası, paket/kaynak önce-sonra hashleri ve ZIP CRC doğrulandı |

Shader simülasyonunun test edilen iki kaynak dosyası final 1.6.1 ile byte düzeyinde aynıdır; önceki çalıştırmalar yeni çalıştırılmış gibi sayılmadı. Kurucu testleri x64, x86 D3D9 ve x86 D3D11/DXGI yerleşimlerinde gerçek paket baytlarını kullandı. Sentetik oyun PE'leri çalıştırılmadı. INI değişiklikleri, model sentinel verisi ve oyun verileri doğrulandı.

Kaynağı artık bulunmayan `test_anr_installer` ve `test_stability_installer_1472` ayrı `not_applicable` kayıtlarıdır; geçti sayılmadılar.

### İlk başarısızlıkların kaydı

İlk geniş koşum 182 başarı/16 başarısızlık verdi. Fixture/çıkarma arayüzleri, eksik tarihî kurucular, araç/asset girdileri ve Türkçe katalog sorunu ayrıştırıldı. Son 198 komut final kaynakta baştan çalıştırıldı; eski kısmi sonuçların toplamı değildir.

İlk gerçek tam paket kurulum turunda geri alma sonrası yeniden yükseltmenin kalıcı yedek kopyası uyuşmadı. Canlı preflight 1241 kayıtla eşleşirken yedekte 49 yol eksik ve dört dizinin türü farklıydı. Bütünlük kontrolü canlı değiştirmeden durdu. Aynı paket ve assertion'lar daha geniş geçici alanda sekiz lifecycle komutunu geçti; son 16 vaka da değişmemiş depo test kaynaklarıyla baştan çalıştırıldı. Dosya sistemi, konum ve kapasite birlikte değiştiğinden **ENOSPC kesinleşmiş kök neden değildir**. İlk hata ve A/B kanıtları korunur.

## Kurulum ve bileşen kökenleri

1. Oyunu kapat ve ZIP'i çıkar.
2. `Lemmylevni-1.6.1/KUR.bat` çalıştır; Black Flag için `AC4BFSP.exe` seç.
3. Mevcut kurulumda aynı modla devam et. Menü/günlük ürün sürümü `1.6.1-lemmylevni` olmalıdır.
4. Önceki sürüme dönüş `GERI-AL.bat`, kaldırma `KALDIR.bat`.

Ana paket çekirdek, kurucu, x86 köprü ve FG bağımlılıklarını içerir. NR model ağırlıkları ayrıca paketlenmedi; mevcut model dosyaları ve INI ayarları korunur. Kullanıcının F5/NR seçimi, model, çarpan ve telemetri tercihleri kurulumla zorla değiştirilmez.

Yeni çekirdek ve x86 DXGI proxy aynı final commit'ten derlendi. Devralınan helper, NR tekrar aracı ve Mochizuki runtime için kayıtlı kaynak girdileri/binary kimlikleri eşleşti; eski derleme kökenleri yeniden etiketlenmedi. Bütün SDK/CRT transitif girdileri ve bütün vendor kaynakları kanıtlanmış sayılmaz.

## Kaynak farkı ve sonraki devam

`Dogrulama-1.6.1/kaynak-yamasi/1.5.7-to-1.6.1.patch` doğrulanan yerel 1.5.7 temelinden final kaynak ağacını birebir yeniden oluşturdu.

- Temel yerel commit: `1afacb4185ef17443d5e5d8bad5eef8989e9a60f`.
- Patch SHA-256: `9db59b844fa2ecdd44e427c47fd09ac55b9c42d3456f53bb06f21841625e77e2`.
- Kayıtlı uzak envanter ile yerel temel ağacın 8215 yaprak girdisi aynı; tree kimlikleri aynı değildir.
- Bu yama bir tam bağımsız kaynak arşivi değildir; doğru temel gerekir.
- Önceki üretim kodu yayınlama girişimi otomatik onay denetimince engellendi. Bu proje hafızası kaydı, kullanıcının sonraki açık Notion/GitHub kayıt isteğine dayanır.
- Yeni çalışmaya başlamadan bu kayıt, Notion proje hafızası ve teslim raporundaki kaynak/binary kimlikleri esas alınmalı.
- Gerçek Windows/GPU/oyun ölçümü yapılmadan `fps_gain_verified=false` veya `windows_gpu_verified=false` değiştirilmemeli. Diğer sürümlerin CI/WARP sonuçları bu 1.6.1 binary'sine otomatik taşınmamalı.
