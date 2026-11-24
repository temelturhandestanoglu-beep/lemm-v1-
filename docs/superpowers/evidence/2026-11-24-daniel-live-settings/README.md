# Daniel NR canlı ayar bağlantısının kanıtı

Kaynak teşhisi yayımlanmış `b5159982b03b3ae060efac51284dace26d69400f` sürümüne aittir. Kaynak raporlarındaki satır numaraları bu commit üzerinden okunmalıdır; göreli dosya bağlantıları projenin aynı dosyalarını gösterir.

- `HOST-REFRESH.md`: exact hostun Present → INI → NR parametre yolu. DLL yürütülmedi.
- `PACKAGED-CONTRACT.md` ve şema: paketin kendi canlı ayar sözleşmesi ve export sınırı.
- `SOURCE-CONTROLS.md`: ilk 2.3.7 Opti bağlantısı ve dış görüntü kontrollerinin kapsamı.
- `menu-red.json`: derleme başarılı; dört gerçek ImGui etkileşimi eski özel INI nedeniyle başarısız.
- `menu-edges-red.json`: failed_revert hatası, yedi geçen kontrol.
- `menu-green.json`: sekiz gerçek ImGui davranış kontrolü.
- `readback-red.json`: belirsiz yazı sonrasında eski değere dönüşte hatalı no-op.
- `runtime-green.json`: başlangıç ve canlı ayar yolu için 60 CPU/sanitizer vakası.
- `menu-hidden-red.json`: önceki sekiz kontrol geçerken, gizlenen sürgünün
  iletimi ve gizli yazma hatası iki gerçek davranış hatası üretir.
- `menu-hidden-green.json`: gizleme ve yeniden deneme dahil on ImGui vakası.
- `INDEPENDENT-REVIEW.md`: tek bağımsız inceleme, bulgular ve yürütücü kararları.

Test komutları ve kaynak hashleri JSON kayıtlarında bulunur. Bunlar ürün derlemesinden önceki hedefli RED/GREEN kayıtlarıdır. Tam paketin taze CPU akışı ve yedi ürün rolü ayrıca son kaynak commit'ine bağlı makbuzlarla doğrulanır. Dosya iletim testi vendor hostu veya GPU/modeli çalıştırmaz.

Host DLL ve manager ikilisi bu kanıt dizinine kopyalanmadı. Bounded instruction parçaları yalnız mekanizmayı açıklayan kanıttır; üründen özel RVA çağrısı yapılmaz.
