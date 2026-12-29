# 2.1.20, 2.1.22 ve kararlılık adayının karşılaştırması

2.1.20 tek yayın, kararlılık ve geri dönüş referansı. Ürün tabanı 2.1.22. Adayda 2.1.22'nin özellikleri ve görüntü yolu korunuyor. Aday deneyleri 8bfa168d ağacındaki ürün dosyalarına dayanır. İki sürüm arasındaki tüm değişiklikleri kararsızlık saymıyoruz. Aynı girdi ve ayarda yanıt, yol, çıktı ve kaynak farklarını ayırıyoruz. Önceki görüntü, gecikme ve kaynak eşikleri korunur.

| Girdi | Sabit sürüm | ZIP bayt | SHA-256 |
|---|---|---:|---|
| Yayın ve geri dönüş | ad0e36ff6a0ab158e46c557c46843413590fe635 | 425753596 | 1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c |
| Geliştirme tabanı | 63312fbb6eed0e4ce8f803119dc171c88f5ac9be | 392057798 | 5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759 |
| K2 | 8bfa168d8acf5b718d45518c34f2af0e6d537dc6 ile aynı ürün | yok | İş içinde derlenen DLL ayrıca doğrulanır |

* 404 test girdisi eksikliğidir. Yerel çalışmalarda doğrulanmış özgün ZIP'ler. GitHub işlerinde [bakım kaydındaki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/02a6a45fffd98ea05520c77fddb3de2072af9fa6/docs/arsiv/2026-12-30/BAKIM.md) aynı baytlar veya korunan 2.1.20 yayını. 2.1.19, 21 ve 22 süreli arşiv kimlikleri 17873061821, 18039665034 ve 18159712774. Boyut ve özet geçmeden kurulmaz. Başka sürüm ikame edilmez.
* Aynı Windows WARP istemcisi, x64, her kurulumda FG kapalı, otomatik menü, Silver Optimized ve Sade 2,00 isteği, Parlak açık. Ortak INI geçici deney kopyasıdır. WARP'ta RDNA4 beklenmez. Kimlikler istek kanıtıdır, etkin model veya oyun kabulü için yeterli değildir. Aynı çıktı, COM veya gecikme varsayımı yok. Kodsuz WARP kontrolü bağımsız. 120 dk sabit yük ve 30 dk 1920×1080 ↔ 2560×1440, her çözünürlüğe ayrı seri. İlk 120 sn hariç. Her değişken koşuda en az 100 tam geri dönüş. Önceki varsayılan ayar koşuları korunur, iki farklı deney havuzlanmaz.
* DX9 Classic ve Ex, ayrı istemci ve yardımcı, 3 tekrar, NR ve FG kapalı. K2 yalnız kurulum doğrulamasından sonra geçici yardımcıdaki x64 DLL'yi değiştirir. OpenGL GDI Generic, kapalı ve otomatik menü, her sürümde üç yeni süreç. Aynı GDI sürücüsü ve otomatik menüyle çöken eski vaka korunur.
* Aynı destekli ortak ayarlar, sanal beklemeler ve Sade V3 yolları ayrıca sınanır. 2.1.20'de olmayan profil veya yöntem hafızası gibi özellikler eski sürümde varmış gibi sayılmaz. Bir dalda olmayan işlevi devre dışı bırakarak yeni dalı eşitleme yok. K2'de 2.1.22 özellikleri ayrıca sınanır. Kullanıcının kayıtlarına dokunulmaz. Gerçek oyun ve fiziksel gecikme bağımsız koşuldur.
