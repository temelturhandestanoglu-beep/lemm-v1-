# Lemmylevni 1.1 — Mochi 0.1.0 Base

Bu sürüm, Lemmylevni 1.04 rc2 üzerine Mochizuki DLSSNR-AMD v0.1.0 çekirdeğini ve resmî işlevlerini taşır. Konuşmalarda kullanılan “0.10” ifadesinin bu paketteki tam upstream etiketi **v0.1.0**'dır.

Bu tam kurulum paketidir. Kurulum, geri alma ve kaldırma için sırasıyla `KUR.bat`, `GERI-AL.bat` ve `KALDIR.bat` kullanılır. Oyunu kapatıp `KUR.bat` ile oyun dosyasını seçin. Mevcut kurulumun üstüne kurarken kayıtlı profil korunur. Yeni paketin dosyalarını oyun klasörüne elle dağıtmayın; kurucu dosya kimliklerini, yedekleri ve model verilerini birlikte yönetir.

## Mochi denetimleri

Mochi sayfasında **Mochi 0.1.0 işleme yolu** bölümü bulunur. Tek Mochi çekirdeği, aynı anda yalnız bir etkin kaynak yolu kullanır:

- **Lemmylevni uyumluluk denetimleri:** mevcut Lemmylevni ayarları, F5 ile ilişkili entegrasyon ve eski Experimental/INT4 seçenekleri. Bu yol da yeni 0.1.0 ağ çekirdeğini kullanır.
- **Resmî Mochi denetimlerini aç:** resmî modeller, katmanlar, RenoDX/wilsjo2 işleme, Present yolu, Frame Reuse, D3D12 Passthrough ve resmî tanılama arayüzü.

**Tüm resmî ayarlar ve katman dosyası** bölümünde aynı `dlssnr-amd.ini` dosyası düzenlenebilir. Düzenlerken başka bir arayüz dosyayı değiştirmişse eski düzenleme yeni ayarların üzerine yazılmaz; dosyayı yeniden okuyup değişikliği uygulayın.

Kayıtlı Lemmylevni profili ilk geçişte uyumluluk yolunda korunur. Resmî yola özel bir özelliği kullanmak için resmî denetimleri açın. Eski Experimental, eski INT4 veya uyumluluk yoluna özel bir seçenek etkinse, gerekli model/yöntem değişikliği ekranda açıklanır. Small yerine Silver gibi başka bir model ailesi sessizce seçilmez. Resmî çekirdeğin aynı model ailesinde optimize düzeyden daha düşük düzeye veya standart hesaba dönme davranışı korunur; kullanabileceği bütün ağırlıklar ve shader dosyaları önceden doğrulanır.

## Modeller ve profil geçişi

Resmî Silver Aardwold, Small FP8 ve optimize modellerin verileri yeni çekirdekle birlikte gelir. Model ağırlıkları yerel, kimliği doğrulanmış NVIDIA model kaynağından hazırlanır. Kullanıcı tarafından belirtilen kaynak ve mevcut geçerli ağırlıklar korunur. Paketteki mevcut NVIDIA modeli de uygun olduğunda bu hazırlıkta kullanılabilir.

Eski Experimental ve eski INT4, yeni optimize modellerle aynı değildir. Ayrı veriler olarak korunurlar. Eski Optimized Quality tercihi yeni varsayılan kaliteye dönüştürülmez. Kaydedilmiş Fast yöntemi, geçiş sayısı, çözünürlük ve `Reset Warm-up = 0` gibi tercihler anlamlarına göre taşınır. Eski ve yeni INI enum sayıları doğrudan kopyalanmaz.

## F5 ve resmî ekran görüntüsü

F5 mevcut Lemmylevni işlevinde kalır. Resmî ekran görüntüsünü kendi arayüzündeki düğmeden veya F5 dışında bir tuşa atayarak kullanın. Daha önce tam kararlı çalışmayan F5 yolları korunmuştur; bu sürümde bütün oyunlarda düzelmiş oldukları iddia edilmez.

## Doğrulama

`TEST-SONUCLARI.json` ve `evidence/1.1/` bu paketin kaynak, derleme ve CPU test kimliklerini içerir. Kurulum test raporu, paketin `installer/critical-files.txt` SHA-256 değeriyle eşleştirilir. `TEST-KAPSAMI` bilgisi `RAPOR-KAPSAMI.md` içinde, kalan koşullar `KNOWN-LIMITATIONS.md` içinde açıklanır.

Bu çalışma ortamında gerçek Windows sürücüsü ve fiziksel GPU üzerinde oyun testi yapılmamıştır. Yazılım testlerinin geçmesi bütün oyunlarda kararlılık veya FPS artışı garantisi değildir. 1.1, bundan sonraki çalışmanın temel sürümüdür; ölçülmemiş oyun sonuçları başarı olarak kaydedilmez.

## Kaynak kimliği

- Önceki ürün: Lemmylevni 1.04 rc2, `5366a762494729e3e8c5c15e19392a5218b1ee59`.
- Yeni Mochi kaynağı: [DLSSNR-AMD v0.1.0](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/a0b75c37f9cb78d59fee830301607f1a5f72c875), `a0b75c37f9cb78d59fee830301607f1a5f72c875`.
- Bu paketin kesin ürün commit'i: `SOURCE_REVISION.txt`.
- Upstream ve ürün uyarlamalarının dosya kimlikleri: `evidence/1.1/mochi110-upstream.json`.
