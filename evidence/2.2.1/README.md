# Lemmylevni 2.2.1 · AMD MFG ve eski oyunlar

[Kurulum ve çıkış seçimi](../../lemmylevni/OKU.md) · [2.2 kaynak karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/lemmylevni-2.2...work/lemmylevni-2.2.1)

AMD MFG bu pakette NoExcuse-FG v1.5.5.1 tabanlı özel bir sağlayıcı ile AMD FidelityFX kare üretim dosyasını kullanır. OptiScaler girişleri, ayarları ve etkin çıkışı yönetir. [Bileşenlerin kaynağı ve lisansı](../../tools/amd-mfg/NOTICE.md) kayıtlıdır. Windows 11, uyumlu RX 9000 ve DX12 sunumu gerekir. Eski oyunlar için doğrudan oyun desteği olmadan görüntüden tahmin yapılır.

| İş | Uygulama ve denetim |
|---|---|
| 1. Tek menü | [Insert → FG](menu.md) içinde sabit 2×–6× veya dinamik üretim seçilir. İstenen ayarla son gönderilen grup ayrı gösterilir. |
| 2. Tek kontrol noktası | [Sağlayıcının](provider.md) ayrı Home menüsü, bağımsız kısayolları ve ikinci temel FPS sınırlayıcısı kaldırıldı. |
| 3. Yükselticisiz giriş | [Son görüntüden](guides.md) optik akış ve derinlik hazırlanır. Oyunun kendi yükselticisi çalıştığında öncelik gerçek girdilerdedir. |
| 4. Köprüler | DX11 ve 32 bit oyunların 64 bit yardımcısı DX12 sunumunu kullanır. [Doğrudan 64 bit D3D9](dx9.md) pencereli veya kenarlıksız mod ve d3d9.dll bağlantısı gerektirir. [Kurulum ve geçişler](installer.md) iki mimariyi kapsar. |
| 5. Ortak görüntü işleme | Varsayılan FidelityFX veya seçili F5 hareketi, mevcut NR ayarları, sahne kesimi ve yeniden başlama bilgisi kullanılır. XeFG'ye özgü HUD ve zamanlama kodu AMD çıkışında çağrılmaz. |
| 6. AMD kare süresi | [Kaynak kare süresi ve tek kullanımlık girdiler](dispatch.md), sağlayıcıya gönderim, çarpan, DFG ve VRR denetimleri birlikte çalışır. |
| 7. Geri dönüş | Eski oyun yolunda ön denetim başarısızsa zincir oluşturulmadan XeFG, o da yoksa oyun kareleri seçilir. Çalışan zincirde canlı sağlayıcı değişimi yapılmaz. Geçersiz veriyle üretim durur. |
| 8. XeMFG ve 2,00 | [17 kaynak kaydı](../../tests/lemmylevni2/pins221.py) doğrudan 2.2 ile karşılaştırılır. [Zamanlama denetimi](../../tests/lemmylevni2/smooth_lock.py) ortak dosyalardaki gözden geçirilmiş farkları geri alıp eski tabanla karşılaştırır. |

## Başlangıç ve eski profil

[Başlatma deneyi](../../tests/lemmylevni2/legacy221.py) sahte aygıtlarla gerçek seçim kodunu çalıştırır. Eski bir ayar dosyasındaki ForceXeLL seçeneği AMD seçimini başlangıçta ezebiliyordu. Düzeltme öncesinde hata üretildi. AMD çıkışı ile yükseltici girişi veya son görüntüde otomatik giriş seçilmişse ForceXeLL yalnız o oturum için devreden çıkar. Test 120 profilde kayıtlı ve etkin değerleri ayrı ayrı denetler. Başka bir XeFG profiline kaydedilmiş ayarlar değiştirilmez.

## Sınırlar

- Deneylerdeki sahte aygıt ve yazılımsal grafik sonuçları fiziksel kart ölçümü vermez. RX 9070 XT üzerinde oyun, FPS, gecikme, VRAM ve görüntü kalitesi bu kayıtla doğrulanmadı.
- Eski oyunlarda düz derinlik, örtülen nesnelerin arkasındaki ayrıntıyı açıklamaz. Hızlı dönüşlerde, saç ve altyazıda iz görülebilir. Bir çarpan seçilmesi her karede o oranda üretim yapılacağını garanti etmez.
- Doğrudan 64 bit OpenGL ve Vulkan için XeFG yolu korunur. Doğrudan 64 bit D3D9 özel tam ekran ve FLIPEX ile desteklenmez. 32 bit OpenGL ayrı bir köprü üzerinden çalışır.
- Modern yükseltici profilinde kullanılabilir özel sağlayıcı bulunmazsa standart FSR FG çalışabilir. Etkin çıkış FG sayfasından izlenebilir.
