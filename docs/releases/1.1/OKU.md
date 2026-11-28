# Lemmylevni 1.1 Base R5 — Mochi 0.1.0

Bu sürüm, Lemmylevni 1.04 rc2 üzerine Mochizuki DLSSNR-AMD v0.1.0 çekirdeğini ve resmî işlevlerini taşır. R5, XeFG uyarılarının hata sayılmasını, native HUD/UI kaynak eşleşmesini ve reset kayıtlarının kare kimliği çakışmalarını düzeltir. R4'ün yüksek hassasiyetli shader taşıyıcısı ve zorunlu native rehber düzeltmeleri korunur. R3'ün NR sürekliliği ve görünür resmî menüleri, R2'nin shader hazırlığı ve eski Experimental/INT4 Mixed seçeneklerinin kaldırılması korunur. Konuşmalarda kullanılan “0.10” ifadesinin bu paketteki tam upstream etiketi **v0.1.0**'dır.

R4 ayrıca resmî **v0.1.0-hotfix** kaynağından seçilen Mochi düzeltmelerini içerir: hareket vektörü dokusunun başlangıç konumu, bu alana ait taşmaya dayanıklı sınır denetimi, sistem dışı DXGI kancalarının yalnız ilgili arayüz yuvasına uygulanması ve iki hızlandırılmış temporal shader'ın resmî taşıyıcı eşlemeleri. Paket hazırlanırken eksik native taşıyıcılar da denetlenir. Ayrıntılı kaynak ve kapsam kaydı `evidence/1.1/mochi110-hotfix.json` içindedir.

Bu tam kurulum paketidir. Kurulum, geri alma ve kaldırma için sırasıyla `KUR.bat`, `GERI-AL.bat` ve `KALDIR.bat` kullanılır. Oyunu kapatıp `KUR.bat` ile oyun dosyasını seçin. Mevcut kurulumun üstüne kurarken kayıtlı profil korunur. Yeni paketin dosyalarını oyun klasörüne elle dağıtmayın; kurucu dosya kimliklerini, yedekleri ve model verilerini birlikte yönetir.

## Mochi denetimleri

Mochi sayfasında **Mochi 0.1.0 işleme yolu** bölümü bulunur. Tek Mochi çekirdeği, aynı anda yalnız bir etkin kaynak yolu kullanır:

- **Lemmylevni uyumluluk denetimleri:** mevcut Lemmylevni ayarları, özel Fast/Neural Detail yöntemleri ve F5 ile ilişkili entegrasyon. Bu yol da yeni 0.1.0 ağ çekirdeğini kullanır.
- **Resmî oyun kaynağına geç:** resmî modeller, katmanlar, RenoDX/wilsjo2 işleme, Present yolu, Frame Reuse ve D3D12 Passthrough için kaynak yolunu seçer.
- **Resmî pencereyi aç:** seçili resmî yolun tam arayüzünü açar. Pencereyi açmak işleme yolunu veya model tercihini değiştirmez.

**Mochi 0.1.0 yenilikleri** motor seçiminin hemen altında, başlangıçta açık gelir. Dört sekme vardır:

- **Ağ ve bellek:** resmî model ve Optimized seviyesi, 16/32 bit geçmiş, Residency, Memory Guard, Style Grade hızlandırma, Resize History ve OSD.
- **Katmanlar:** çoklu katmanlar, düzenlenen katman, RenoDX/wilsjo2, çalışma yeri ve katman modeli. İlk katman mevcut görüntü ayarlarından oluşturulur; ek kopya kapalı ve kısayolsuz başlar.
- **Kare işleme:** resmî Interleaved, Extrapolation, Feedback, Hybrid, Edit strength; yöntemin kendi kuvvet/ayrıntı ayarları, derinlik denetimi ve Frame Reuse.
- **Present ve HUD:** RenoDX Present kaynakları, HUD koruması, karşılaştırma ve seçilen katmanın ağ tanılaması.

Seçimler **Uygula** düğmesine kadar dosyaya yazılmaz. Uyumluluk yolunda sekmeler görülebilir; bu yola uygulanamayan resmî denetimler kapalı gösterilir. Preprocess, tam görüntü ayarları, kısayollar, ekran görüntüsü ve ayrıntılı çalışma raporları resmî pencerede korunur. Frame Reuse için gerçek hareket girdisi ve Present gerekir; Interleaved ile birlikte etkinleştirilemez.

**Tüm resmî ayarlar ve katman dosyası** bölümünde aynı `dlssnr-amd.ini` dosyası düzenlenebilir. Düzenlerken başka bir arayüz dosyayı değiştirmişse eski düzenleme yeni ayarların üzerine yazılmaz; dosyayı yeniden okuyup değişikliği uygulayın.

Kayıtlı Lemmylevni profili ilk geçişte uyumluluk yolunda korunur. Resmî yola özel bir özelliği kullanmak için resmî kaynak yolunu seçin. Uyumluluk yoluna özel bir yöntem etkinse gerekli değişiklik ekranda açıklanır. Resmî çekirdeğin aynı model ailesinde optimize düzeyden daha düşük düzeye veya standart hesaba dönme davranışı korunur; kullanabileceği bütün ağırlıklar ve shader dosyaları önceden doğrulanır.

## Modeller ve profil geçişi

Resmî Silver Aardwold, Small FP8 ve optimize modellerin verileri yeni çekirdekle birlikte gelir. Model ağırlıkları yerel, kimliği doğrulanmış NVIDIA model kaynağından hazırlanır. Kullanıcı tarafından belirtilen kaynak ve mevcut geçerli ağırlıklar korunur. Paketteki mevcut NVIDIA modeli de uygun olduğunda bu hazırlıkta kullanılabilir.

Eski Experimental seçimi resmî Small FP8'e; eski INT4 Mixed seçimi resmî Silver Aardwold'a taşınır. Bunlar aynı hesaplama olarak sunulmaz. Resmî optimize modellerin INT4 kalite düzeyleri ve Small Ultra SINK verisi korunur. Güncel şemada açıkça seçilmiş resmî model ve kalite düzeyi, dosyada kalmış eski host bayrakları yüzünden değiştirilmez.

Eski Optimized Quality tercihi yeni varsayılan kaliteye dönüştürülmez. Kaydedilmiş Fast yöntemi, geçiş sayısı, çözünürlük ve `Reset Warm-up = 0` gibi tercihler anlamlarına göre taşınır. Eski ve yeni INI enum sayıları doğrudan kopyalanmaz. Kaldırılan model dosyaları yükseltmede yalnız bilinen eski içerikleriyle eşleşiyorsa temizlenir; kullanıcıya ait farklı içerikler ve geri alma yedekleri korunur.

## R5: stabilite düzeltmeleri

XeFG'nin pozitif uyarıları geçerli kaynakları silmez veya hazır kareyi reddetmez. Native Frame Reuse açıkken HUD/UI, constants ile aynı gecikmeli kaynak kareyi kullanır; ileri kareler ayrılmış kaynağı ezemez. Tam ID ile reset takibi, aynı dört yuvalı doku indeksine düşen kareleri ayırır. Ayrıntılar `1.1-YENILIKLER.md` ve `KNOWN-LIMITATIONS.md` içindedir. İlk UI'nin constants'tan sonra gelmesi açık sınırdır.

## R4: yüksek hassasiyet ve Frame Reuse

`NR_HPASS=1` yolundaki `temporal_post_fp32hp_grade_accel.spv`, doğrulanmış `temporal_post_fp32_grade_accel.spv` taşıyıcısına eşlenir. Taşıyıcı shader daha küçük bir bağlama kümesi kullanır; asıl hızlandırılmış pipeline'ın 12 bağlamalı düzeni, ACO makine kodu, özgün iş grubu ve push sabitleri korunur. Bu değişiklik model, kalite veya varsayılan işleme yolunu değiştirmez.

Normal ve resmî optimize INT4 paketlerindeki açık eşleme listeleri, H16 ve HP hızlandırılmış temporal shader'ları hotfix'in aynı native taşıyıcısına yöneltir. H16'nın önceki R2/R4 genel taşıyıcı seçimi böylece resmî hotfix ile hizalanır. Asıl hızlandırılmış ACO makine kodu ve model ağırlıkları değişmez.

Native Frame Reuse'un incelenen depth/motion yolunda sıfırlama kararı, sabitler sağlayıcıya gönderilmeden önce verilir. Gecikmeli hareket/derinlik geçmişinin kare kimliği denetlenir; başka kareye ait sıfırlama işareti tüketilmez. Kullanılacağı taahhüt edilen rehberler ilgili Present'e kadar sonraki karelerin yazımından korunur. Ertelenmiş kopya yalnız kendi yakalama kimliği hâlâ geçerliyse çalışır. Başarısız sağlayıcı çağrısı, iptal ve bağlam temizliği ayrı ele alınır. Ayrıntılı çağrı sırası ve kaynak ömrü kanıtı ayrı test sonuçlarındadır. Geç isteğe bağlı UI girdilerine ait açık sınırlar `KNOWN-LIMITATIONS.md` içindedir. Bu CPU kontrolleri fiziksel XeFG sunum kabulü değildir.

## R3'ten taşınan süreklilik düzeltmesi

Uyumluluk yolunda Fast/Neural Detail/Interleaved değişimi aktif oturumu kapatmadan sonraki ayar kopyasına aktarılır. Model veya native çalışma yolu değişimi hâlâ mevcut GPU işinin tamamlanmasını bekler. Geçici kare atlamalarında FFX geçmişi sıfırlanır; sağlıklı hesaplama kaynakları yeniden oluşturulmaz. Kesintiden sonraki geçersiz hareket girdileri yine reddedilir.

Kullanıcının son R2 oturumunu kendisinin kapattığı doğrulanmıştır. O kayıt NR kesintisi incelemesine aittir; yeni bir çökme olarak sınıflandırılmaz. R5 fiziksel oyun koşusu bu hazırlama ortamında yapılamaz.

## R2'den taşınan açılış düzeltmesi

İlk paketten gelen iki kayıt, `temporal_post_fp32h16_grade_accel.spv` için taşıyıcı bulunamadığında sürücünün özgün SPIR-V derleme yoluna girdiğini gösterdi. İlgili çökme dökümü, hatayı pipeline capture çağrısına eşledi. R2 bu shader için mevcut uyumlu taşıyıcıyı kullanır; hızlandırılmış ACO kodunu, çalışma grubu boyutunu ve push sabitlerini korur. Bu, fiziksel GPU'da yeni paketin kabul testi yapılmış olduğu anlamına gelmez.

Taşıyıcısı bulunmayan diğer ACO shader'ları için de doğrulanmış pipeline binary önbelleği kullanılır. Sürücü, GPU, shader, ACO kaydı veya derleme kimliği değiştiğinde eski kayıt yeniden kullanılmaz. İlk soğuk derleme süresiyle sonraki açılış süresi ayrı değerlendirilmelidir; ölçülmüş bir R2 FPS veya açılış yüzdesi ilan edilmez.

## F5 ve resmî ekran görüntüsü

F5 mevcut Lemmylevni işlevinde kalır. Resmî ekran görüntüsünü kendi arayüzündeki düğmeden veya F5 dışında bir tuşa atayarak kullanın. Daha önce tam kararlı çalışmayan F5 yolları korunmuştur; bu sürümde bütün oyunlarda düzelmiş oldukları iddia edilmez.

## Doğrulama

`TEST-SONUCLARI.json` ve `evidence/1.1/` bu paketin kaynak, derleme ve CPU test kimliklerini içerir. Kurulum test raporu, paketin `installer/critical-files.txt` SHA-256 değeriyle eşleştirilir. `TEST-KAPSAMI` bilgisi `RAPOR-KAPSAMI.md` içinde, kalan koşullar `KNOWN-LIMITATIONS.md` içinde açıklanır.

Bu çalışma ortamında gerçek Windows sürücüsü ve fiziksel GPU üzerinde oyun testi yapılmamıştır. Yazılım testlerinin geçmesi bütün oyunlarda kararlılık veya FPS artışı garantisi değildir. 1.1, bundan sonraki çalışmanın temel sürümüdür; ölçülmemiş oyun sonuçları başarı olarak kaydedilmez.

## Kaynak kimliği

- Önceki ürün: Lemmylevni 1.04 rc2, `5366a762494729e3e8c5c15e19392a5218b1ee59`.
- Yeni Mochi kaynağı: [DLSSNR-AMD v0.1.0](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/a0b75c37f9cb78d59fee830301607f1a5f72c875), `a0b75c37f9cb78d59fee830301607f1a5f72c875`.
- Bu paketin kesin ürün commit'i: `SOURCE_REVISION.txt`.
- Kaynağın geri kurulması ve hangi kanıtın bu sürüme ait olduğu: `SOURCE-RECOVERY.md`.
- Upstream ve ürün uyarlamalarının dosya kimlikleri: `evidence/1.1/mochi110-upstream.json`.
