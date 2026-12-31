# G32 ile Neverball 1.6.0

**Canlı araştırma istemcisi.** Model açıkken sahne değişiyor. Görüntü, donanım ve oynanabilirlik kabulü yok. [Sonuçlar](SONUC.md) · [Kaldığı yer](DEVAM.md) · [Ön kayıt](ON-KAYIT.md) · [Model defteri](models/catalog.json)

İstemci kişisel kurulumdan ayrı, çevrimdışı ve sessiz çalışır. Yalnız o anki tam çözünürlüklü RGB sahnesine erişir. İlk durum kapalı. Enter ile bölüme girin, **F3** ile açıp kapatın. Başlıkta `g32 6d1486568826`, ON/OFF, son işlenen kare ve yükleme durumu görünür. Esc ile menüye dönün ve oyundan çıkın veya pencereyi kapatın. Düz gri karede değişim beklenmez. Başka bir oyuna dosya kopyalamayın.

## Windows x64

G32 için [kurulum kılavuzu](windows/KULLANIM.md). Windows üzerinde gerçek çalışma doğrulanmadı. Linux'ta Windows x64 hedefi için derleme ve ikili içeriği kontrol edildi. İlk hazırlıkta kaynak ve bağımlılıklar sabit özetlerle indirilir, gömülü Python ve Zig ayrı dizinde kullanılır. Kullanıcının yeniden eğitim yapması gerekmez. Üçüncü taraf oyun dosyaları veya derlenmiş oyun dağıtılmadığı için ilk kurulum yerelde derler. Kısa yol adına ve en az 4 GiB boş alana sahip yeni bir dizin kullanın.

`g32-win.zip` SHA-256 değeri `a598fe85a91d77830dd16aa3ca069f16ba4f6ac84e9df0102b4d50fc1cc7205d`. Genel kılavuzdaki örnek `s32-win.zip` yerine bu dosyayı kullanın. PowerShell 5.1 üzerinde, doğrulanmış ZIP'i açtığınız dizinde çalıştırın.

```powershell
.\LNR.ps1 -Action Kontrol
.\LNR.ps1 -Action Kur
.\LNR.ps1 -Action Dogrula
.\LNR.ps1 -Action Oyna -Height 1440 -Level easy
.\LNR.ps1 -Action Test -Level fence
.\LNR.ps1 -Action Olc -Height 1080
.\LNR.ps1 -Action Olc -Height 1440
.\LNR.ps1 -Action GeriAl
.\LNR.ps1 -Action Asil
```

Ayrı [uzun oturum aracı](supplement/windows_long/UZUN.md) kurulumdan sonra ve geri almadan önce kullanılır. Bu eki ana paketin içine koymayın. GPU ölçümlerini yaparken başka oyun, eğitim ve derleme çalıştırmayın. Sürücünün kart kimliğini, sunum yolunu ve doğrudan giriş gecikmesini ayrıca doğrulamak gerekir.

Dosyaya erişim yoksa depodaki aynı arşivi Python 3.12 ile `arastirma/lnr/g2` dizininden tekrar üretin. Hedef ZIP önceden var olmamalı.

```sh
python3 s32/windows/pack.py --model g32 --out g32-win.zip
```

## Debian 13 x86-64

Komutlar `arastirma/lnr/g2` içindir. Önceki G2 başlatıcısı farklı paketi açar. Aşağıdaki yeni başlatıcı G32'yi seçer. Özgün S32 ayrı deneme için `--model s32`, E32 için `--model e32` kullanılır. Başka adayın kurulu dosyası yeniden adlandırılamaz. Başlatıcı eksik veya değişmiş kurulumu reddeder. Yerel oyun köprüsünde hatalı ağırlık açılırsa efekt kapalı kalır.

Gerekenler Python 3.12 ve NumPy, GCC/G++ 14, make, curl, dpkg-deb, JPEG 62, PNG 16, libvorbisfile, X11 ve uyumluluk profilli OpenGL 3.3+. Sanal sınama xauth, xkbcomp, GLX ve X11 klavye verisi gerektirir. Araştırma, görüntüleyici ve testler için Tk ile aşağıdaki sabit Python bağımlılıklarını kullanın. [Bağımlılık ve oyun kaynakları](../docs/oyun-kaynak.md).

```sh
python3 -m venv .work/s32-env
. .work/s32-env/bin/activate
python3 -m pip install -r requirements.txt
python3 s32/lnr.py doctor
python3 s32/lnr.py install --model g32
python3 s32/lnr.py play --model g32 --level easy
```

İlk kurulum GitHub ve Debian kaynaklarına erişir. Ağsız tekrar için aynı G2 dizinindeki doğrulanmış `.work/s32/game` önbelleğiyle `install --offline` kullanılabilir. Hiçbir masaüstü görüntüsü kaydedilmez. Aşağıdaki tanı ayrı sanal ekrandaki test penceresini kullanır. Özgün oyun denetimi kaldırmadan sonra yapılır.

```sh
python3 s32/lnr.py audit
python3 s32/lnr.py toggle --level fence
python3 s32/lnr.py controls
python3 s32/lnr.py rollback
python3 s32/lnr.py stock
python3 s32/lnr.py install --offline
```

Kaldırma, sahipliği ve tüm dosyaları doğrulanan aday dizinini kaldırır. Etkin oturum, ek dosya, bağ veya özet değişikliği işlemi durdurur. X11 kaynakları, SDK, stok kopya ve ölçümler yeniden kurulum için ayrı kalır. Ürün dizinine veya kullanıcı profiline yazılmaz.

## Kanıtları denetlemek

```sh
python3 s32/lnr.py verify
python3 s32/lnr.py test
python3 s32/supplement/verify_tests.py
python3 s32/lnr.py parity --vk
python3 s32/lnr.py reference
python3 s32/lnr.py view
python3 s32/lnr.py capture --level easy
python3 s32/lnr.py performance --virtual
python3 s32/lnr.py native-perf
python3 s32/lnr.py stability
```

`verify` teslimin bütünlüğünü ve A–H kararlarını yeniden hesaplar. Komutun çalışması sonuçtaki `accepted` alanını değiştirmez. Pencere içeren tam test takımı kurulu özel SDK gerektirir. Vulkan için [geliştirme ortamı](../docs/vulkan.md), CPU için `parity` yeterlidir. Oyunun görüntü yolu SDL2/OpenGL'dir. Vulkan ayrı yürütücüdür. `capture` çıktısındaki özel klasörü `game-score --input` ile verin. [Görüntüleyici](docs/viewer32.md), [Silver girişi](docs/silver32.md), [pencere testi](supplement/lifecycle32.md). `performance --virtual` yalnız kısa tanıdır. Son iki donanım komutu gerçek X11/DRM gerektirir. Yalnız otomatik rota için ayırdığınız X11 ortamında çalıştırın. FG ve VSync kapalıdır. Gerçek süreyi aşmak için hızlandırılmış saat kullanılmaz.
