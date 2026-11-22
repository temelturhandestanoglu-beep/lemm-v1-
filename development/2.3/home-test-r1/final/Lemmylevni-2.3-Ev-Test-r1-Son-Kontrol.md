# Lemmylevni 2.3 — Ev Test Paketi r1: son kontrol

22 Kasım 2026. Bu paket, önceki Lemmylevni 2.3 ürününü içeren ve evde oyun kabulünü kayda almayı kolaylaştıran tam bir kurulum paketidir. Önceki ZIP'i ayrıca indirmek gerekmez.

## Teslim kimliği

| Alan | Değer |
|---|---|
| Dosya | `Lemmylevni-2.3-Ev-Test-Paketi-r1.zip` |
| Boyut | 347.727.633 bayt |
| SHA-256 | `c7bf8ebe08fb8252b82ad70739fba80c5411226ed8a86129732f85b2139d84f6` |
| Arşivdeki dosya | 2312 |
| Ürün/runtime kaynağı | `a0674f5098cbf20cd5b397abcad5d9c543c1c973` |
| Ek araç ve belge kaynağı | `4c1922316a32ab3f2b43ae4963ad6f86e22816e2` |
| Gerçek RX 9070 XT oyun kabulü | Henüz yapılmadı |
| `stable_release_accepted` | `false` |

## Ne eklendi?

- `TEST-OTURUMU.bat`: seçilen oyunun test öncesi ve sonrası disk/tanı durumunu kaydeder; bu oturumda yeni oluşmuş veya içeriği değişmiş oyun içi tanılama ZIP'lerini tek sonuç ZIP'inde toplar.
- Türkçe ilk kullanım metni ve ayrı senaryolarla oyun kabul planı.
- Alpha10 kaynak incelemesi ve BDA çağrı zinciri karşılaştırması; bunlardan alınan HDR/ReShade/RenoDX, renk parlaması ve pencere sonrası toparlanma senaryoları.
- Yardımcı kaynakları, davranış testleri, Windows kanıtları, bağımsız kaynak incelemesi ve önceki tam 2.3 kaynağından devam etmek için artımlı Git bundle.

`Kurulum/` içindeki **2208 ürün dosyasının 628.028.573 baytı** önceki 2.3 ZIP'iyle doğrudan karşılaştırıldı ve birebir aynı bulundu. Çekirdek, özel NR runtime ve MFG Unlocker 1.7.2.19 değişmedi. Model, tam NR çözünürlüğü, kalite, Fast/Interleaved, FG/F5 ve Türkçe arayüz varsayılanları bu ek paket için değiştirilmedi.

Test yardımcısı oyunu başlatmaz; DLL, ayar veya model değiştirmez; yarım kurulum kurtarma işlemi çalıştırmaz. Sonucu kendiliğinden göndermez. Diskteki çekirdek/NR/MFG dosyalarının doğru olması, bu modüllerin oyunda yüklendiğini veya GPU çıktısının doğru olduğunu kanıtlamaz.

## Gerçek doğrulama sonuçları

| Kontrol | Sonuç |
|---|---|
| Linux PowerShell 7.4.6 davranış testleri | 37/37 geçti |
| Bağımsız kaynak incelemesinde aynı davranış testleri | 37/37 geçti |
| Windows PowerShell 5.1.26100.33822 Desktop davranış testleri | 37/37 geçti |
| Windows'ta üç PS1 dosyasının parser kontrolü | 0 hata |
| Windows'ta gerçek `-STA -File` giriş noktası, `-Target` ile | Exit 0, tek sonuç ZIP'i, oyun dosyaları değişmedi |
| Paketleyici sınır testleri | 10/10 geçti |
| Ürün dosyaları, bağımsız iki ZIP arasında doğrudan byte karşılaştırması | 2208/2208 aynı |
| Son ZIP manifesti | 2311 veri dosyasının hash ve boyutu doğru; manifestle birlikte 2312 dosya |
| Her iki ZIP CRC kontrolü | Geçti |
| Launcher içeriği ve 9 araç/belgenin kaynak commit'ine bağı | Eşleşti |

Bağımsız son arşiv ve doküman incelemesinde açık bulgu kalmadı. Arşiv denetim
kaydının SHA-256 değeri `6f5dac7a512d36fc0f8fc7c3741a32178f9881d5656998c589a6ebfdf1b1098d`,
son kapsam kararının SHA-256 değeri `3088283efe39f81a128edb098f1eb4d61bbd0696516e04fb4784e6dce2c988f8`.
Bu son denetim kayıtları mühürlenmiş ZIP oluşturulduktan sonra üretildi; ZIP'in
içindeki tarihsel kaynak/test kayıtları bunlarla değiştirilmedi.

37 vaka farklı platformlarda tekrarlandı; bunlar 74 veya 111 farklı davranış vakası değildir. Windows runner Windows Server 2025'tir. Kullanıcının Windows 11/RX 9070 XT sistemi, gerçek oyun ve DLL/GPU yürütmesi bu yardımcı testlerinde çalıştırılmadı. Windows dosya seçme penceresi etkileşimli olarak denenmedi; giriş noktası açık `-Target` ile doğrulandı.

Windows işi: [45052138765](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45052138765). Test ve kanıt üretme adımları geçti; **işin toplam sonucu failure olarak kaldı**, çünkü son `upload-artifact` adımı GitHub depolama kotasına takıldı. Kanıt, iş günlüğündeki SHA bağlı aktarımdan geri alındı: 31.957 bayt, 21 ZIP üyesi, 20 manifest girdisi ve CRC doğrulandı. Kanıt SHA-256: `40ad15d2d31011378f2cd20128f68f02a9aafcb33c55e1c7e00b795a47ed09be`.

Son commit yalnız elle uygulanacak test planına üç senaryo ekler. Üç PS1 ve iki Python dosyası, çalıştırılan ve bağımsız incelenen kaynaklarla byte byte aynıdır. Bu eşleme paketteki `Dogrulama/FINAL-KAYNAK-ESLEMESI.json` içinde saklanır. Önceki 2.3 çekirdeği için yapılmış derleme, CPU, shader simülasyonu ve Windows/WARP testlerinin sınırları ürünün `KNOWN-LIMITATIONS.md` ve `OLCUM.md` belgelerinde korunur. Bu ek paketin hazırlanması yeni fiziksel GPU testi sayılmaz.

## Alpha10'dan alınan karar

[TheAutomatic v2.1.0-alpha10](https://github.com/TheAutomatic/dlss-5-amd-project/releases/tag/v2.1.0-alpha10), Windows paketinde Mochizuki 0.0.9m7 kullanıyor. Somut yeniliklerden biri, belirli D3D11→Vulkan oyunlarında tek karelik renk parlamasına yönelik isteğe bağlı keyed-mutex kaynak devri. [PR #3](https://github.com/TheAutomatic/DLSSNR-AMD/pull/3) RX 9070 GRE ve Assassin's Creed Unity üzerinde sınırlı olumlu sonuç bildiriyor; render iş parçacığını bekletebildiği için genel FPS optimizasyonu değil. RX 9070 XT üzerinde ölçülmüş bir kazanç sunmuyor.

[m6 BDA düzeltmesi](https://github.com/TheAutomatic/DLSSNR-AMD/commit/33bca6bc18dc2962ba64332fb0bd448e37002bcb), dışarıdan verilen Vulkan cihazında giriş noktası bulunmamasına karşı koruma ekliyor. Bizim özel runtime Vulkan 1.3 cihazını kendisi oluşturuyor, BDA özelliğini sorgulayıp oluşturma zincirinde etkinleştiriyor ve aynı bayrağı adres çağrısına taşıyor. Aynı hata koşulu yerel kodda gösterilemedi; üretim yaması yapılmadı.

[m5'in yeni rehberli köprüsü](https://github.com/TheAutomatic/DLSSNR-AMD/releases/tag/v0.0.9m5) ve [m6'nın ReShade/RenoDX ve x86 yenilikleri](https://github.com/TheAutomatic/DLSSNR-AMD/releases/tag/v0.0.9m6) için yayın notları GPU üzerinde oyun doğrulamasının henüz yapılmadığını söylüyor. Ayrıca alpha10 [farklı ASI mimarisine](https://github.com/TheAutomatic/dlss-5-amd-project/blob/226f41e59f56cdfb15209105bf64f8c4fa328e02/assets/licenses/Mochizuki_ASI_SOURCES.md) geçmiş; mevcut özel runtime'ın üzerine topluca konacak bir güncelleme değil.

Bu nedenle alpha10'dan DLL/motor veya ortam değişkeni alınmadı. Somut ekleme, ilgili hata koşullarının kabul planına taşınmasıdır. ReShade/RenoDX ve D3D11 senaryoları yalnız zaten bu düzeni kullanan oyunlarda uygulanır. Modelleri veya NR çözünürlüğünü değiştirmek gerekmez. Kaynak incelemesinin tamamı `Dogrulama/alpha10/` içindedir.

## Eve gelince

1. ZIP'in tamamını oyun klasörünün dışında aç. Gerekirse `KUR.bat` ile oyunun gerçek EXE'sini seçerek kur. Aynı 2.3 zaten kuruluysa yeniden kurmak gerekmez.
2. `TEST-OTURUMU.bat` dosyasını aç, aynı EXE'yi seç ve pencereyi açık bırak.
3. Oyunu normal aç. İlk model/shader hazırlığı tamamlanınca OptiScaler'da **Türkçe tanılama raporu → Oyun testini başlat** yolunu kullan.
4. Mevcut model/çözünürlük/FG/F5 ayarlarını sabit tutarak bildiğin bir sahnede tercihen beş dakika oyna. **Testi bitir ve sonucu yaz** düğmesine bas; raporun tamamlanmasını bekle.
5. Oyunu kapat. Test penceresinde Enter'a bas. `Sonuclar/` altında oluşan ZIP'i, oyun adı ve gördüğün sorunun yaklaşık zamanıyla gönder.

Oyun çökerse test penceresine dönüp Enter'a basılabilir. Yeni oyun içi rapor oluşmamışsa sonuç açıkça **oyun kanıtı yok** der. Eski rapor otomatik olarak yeni testin kanıtı sayılmaz. Test planının ek geçiş senaryolarını ilk sabit ayarlı oturumdan sonra ayrı oturumlarda uygulamak neden-sonuç ayrımını korur.

Gerçek kabul; çökme, görüntü/renk bozulması, F5/FG davranışı ve uzun kullanımın kullanıcının oyunu/sürücüsü üzerinde değerlendirilmesiyle tamamlanacak. Şu an FPS artışı veya fiziksel GPU'da kararlılık garantisi verilmiş değildir.
