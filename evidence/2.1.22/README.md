# Lemmylevni 2.1.22 çalışma dalı

Taban [2.1.21](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9532cdcd5d791e10b106ff6b1c886a3a044bd35a). Bu kayıt çalışma dalının geliştirme geçmişini anlatır. Yayın durumu için [sürüm sayfasını](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases) kontrol edin.

**29 Aralık güncellemesi.** [W3](W3.md) ve [oturum denetimi](OTURUM-VE-OLCUM.md) son bulguları içerir. Aşağıdaki donanım bekliyor kayıtları gerçek oyun ölçümleri içindir. 2.1.22 için güncel yayın koşulu aynı kaynakta tüm yazılım işlerinin, üç incelemenin ve arşiv denetiminin geçmesidir. Yayın iş akışı ana dalda ayrıca denetlenir.

[Son denetim](SON-DENETIM.md) · [Sekiz düzeltme](SEKIZ.md) · [Önce oku](#once) · [Kurulum](../../lemmylevni/OKU.md) · [Bilinen sorunlar](#risk) · [Testler ve ölçümler](#tests) · [Kalan işler](#kalan)

<a id="once"></a>
## Önce oku

[Güncel kurulum kılavuzu](../../lemmylevni/OKU.md) · [Boiling için son karşılaştırma](GHOST-HIZ.md) · [Yedi uyumluluk maddesi](YEDI.md) · [Sürüm sayfaları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases)

### İlk kontrol anındaki durum

Bu dal test içindir. Son yayımlanan temel 2.1.21’dir. Buradaki başlangıç kaydı `d0cff7863364c86dece00a3cd44921d6da5492aa` idi. Çalışma ve uzak uç aynıydı. Başlangıçta bekleyen yerel değişiklik ve ayrışan kayıt yoktu. Uzak yönetim belgeleri [ana](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/15e507b7179f1be2d587bc23fd3fc2257544cf3c) üzerinden okundu. [Dal ve çıktı envanteri](DALLAR.md) 51 dal ile 497 geçici dosyayı kapsar. [Ana sayfa önerisi](ANA-TASLAK.md) yalnız bir taslaktır.

[Ürün koşuları][ci] · [İzole kontroller][lab] · [Karşılaştırma tabanı][base] · [Donanım ölçüm yordamı](../../tests/lab222/fps/README.md)

**Geçerli test paketini bulma.** Bu dizini içeren tam SHA’yı ürün koşusunda eşleştirin. Tam paket ile üç açılış işi de başarılıysa koşunun özetindeki **Tam Kurulum ZIP** bağlantısı ve dosya kimliği o SHA’ya aittir. Ara derleme ve envanter kurulmaz. Güncel kimlik kendi commit’ine yazılmaz. Sonuç ve kimlik Actions özetinden ve teslim raporundan okunur. GitHub indirmesi için oturum gerekebilir, saklama süresi 14 gündür.

| İş ve öncelik | Sorumlu ve durum | Bağımlılık ve başlangıç bulgusu | Ana dosyalar ve kayıt | Denetim türü ve koşu | Risk ve sonraki adım |
|---|---|---|---|---|---|
| 1 OpenFG P1 | Codex · Geçti | Oturum zorlaması ve 4/6 seçim | Config.cpp, dllmain.cpp, OpenFG_Bridge.h, menu_common.cpp · 8ca5bc54 | [CPU ve INI](MENU-TAM.md) 64 tur, 30.720 çizim · [CI][ci] | Farklı sağlayıcıları oyunda doğrula |
| 2 Kişi, ten, pozlama P1 | Codex · Geçti | Eksik yardımcı, eski −1, ön işleme kapanması | PersonFiles.h, PersonInference.h, AmdBridge.cpp, MochizukiRenoKeys.inc, DlssNr_Menu.cpp · 086e2843, b074c5c1, de79b5f0, 8ca5bc54 | person222, [skin222](TEN.md), [menü](MENU-TAM.md) · [CI][ci] | Yardımcı standart dağıtımda yok. Gerçek maskeyi ek bileşenle sına |
| 3 Ortak durum P1 | Codex · Geçti | Oturum ve model seçimi ayrı geri bildirim gerektiriyordu | Status222.h, Effective222.h, Inventory222.inc · c1b1e631, 3487683b | [ImGui ve envanter](ETKIN.md) · [CI][ci] | Geri bildirim yoksa doğrulanmadı. Kartta ekran karşılaştır |
| 4 Görüntü ve geçişler P1 | Codex · Geçti | 42 oran hatası, Sade 2,00 değerinin üzerine yazma | Config.h, DlssNr_Menu.cpp, menu_common.cpp, i18n · 8ca5bc54, a86d625f | [700 seçim ve eski profiller](MENU-TAM.md) · [CI][ci] | Özel profilleri ayrı koru |
| 5 Temizlik P2 | Codex · Testte | Tüketilmeyen aktarım, eski anahtar ve proje girdisi | Config.cpp, AmdPreSr.h, OptiScaler.vcxproj, OptiScaler.ini, PACKAGE_RELEASE.ps1 · f10ed3a3 | [Kaynak ve kurulum](AYIKLAMA.md), inventory222 · [CI][ci] | Geçiş sonunda değiştirilmiş dosya ve manifest eşleşmesini denetle |
| 6 Sade ve XeMFG P0 | Codex · Donanım bekliyor | 2.1.21, d0cff78, 1 ve 4 | paired_rgba.py, timing_review217.py · 738c3de0, d135d2fd, a86d625f | [Yazılımsal Vulkan ve CPU](REFERANS.md) · [CI][ci] | Gerçek çarpanlar ve girişten görüntüye süre |
| 6A CoD2 P0 | Codex · Donanım bekliyor | 136 + 140 çağrı, 268 köprü kontrolü | MochizukiNrRuntime.cpp, AmdBridge.cpp, PresentExperimental.h, proxy.cpp, bridge.h, host.cpp · c34ff293, e979c1bd, 8ae79297 | [Günlük, zaman modeli ve Windows](COD2.md) · [CI][ci] | Oyun ile x86 uygulamasını ayrı değerlendir. Gerçek P95 ve P99 ölç |
| 7 İki filtre P2 | Codex · Testte | 8 sonrası D üç çalışma grubu gönderimi | tests/lab222/ghost_replay.* · 63995429 | [A–E HLSL, DXBC ve hata yolları](GHOST-LAB.md) · [CI][ci] | Birleşik E yalnız deney. Gerçek kart kanıtı bekle |
| 8 Silver #503 P0 | Codex · Donanım bekliyor | B için 14 tanım, 7 görünüm, reddedilen istek | Ghost503.h, BoilFilter.h, BoilPass.h, MochizukiBackend.cpp, MochizukiNrRuntime.cpp · 252ed9d1, 7ccaac4d, 972d21a5 | [Komutlar](GHOST-HIZ.md), [doku erişimi](GHOST-TRAFIK.md) · [CI][ci], [deney][lab] | Gerçek B−A ve D−C ölçümü yapılmadan FPS onayı yok |
| 9 Depo ve teslim P1 | Codex · Testte | Geçici dosyalar, eski kurulum ve doğrulanmış taban | README, DALLAR.tsv, GECICI.tsv, lemmylevni-2.yml, upgrade222.ps1 · 1df432a7, fbf50fad, 927a2778 | [Önceki tam koşu][base], [yeni çalışma][ci] | Son SHA ile ZIP’i bağımsız doğrula, süreyi izle |

<a id="risk"></a>
## Bilinen sorunlar

- Eski Cronos kayıtlarında sahne ve yöntem değişti. #503 kapalı ve açık aynı rota yok. [İlk deneyler](DENEYLER.md), [#502 uyumluluğu](JANBLADE-502.md) ve [geçiş tanısı](GECISLER.md) ayrı tutuluyor. Tarihsel kırmızı kontrollerin aynı hatayı yakalaması gerekir. Özellikle bir önceki sunumun yanıtını hemen almak veya iki kare geciktirmek takılma sınırını aşıyor.
- #503 varsayılan kapalı. Gerçek derinlik ve güncel Silver Optimized onayı olmadan çalışmaz. Sade etkinse Frame Reuse bekler. Sahne, yöntem ve ağ değişiminden kaynaklanan maliyetleri tek başına iz azaltmaya yüklemeyin.
- Yarım kalmış model işlemi, sürücü değişimi ve ACO hazırlığı için [kurtarma](ACO-KURTARMA.md) ve [kararlılık](KARARLILIK.md) kayıtlarına bakın. Kişi modeli yardımcısı bulunmayan kurulumda bu özellik kullanılamaz.
- Aday değişikliklerinden sonraki ilk yerel turda Windows istemcisi Linux taramasına girdi. İstemci ayrı test dizinine taşındı. Reset ve boyut testlerinin eksik sahte aygıt alanları tamamlandı. İki Türkçe çeviri iki tabloda bulunuyordu. Eski Türkçe adlarla tek tabloya alındı. Bu kontroller yeniden geçti.

<a id="tests"></a>
## Testler ve ölçümler

Değişikliklerden önce tamamlanan son koşu [52388406333][base], SHA [d0cff78](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d0cff7863364c86dece00a3cd44921d6da5492aa), Linux testleri, Windows derlemesi ve WARP, tam paket, yükseltme ve üç açılış dahil 15/15 başarılı. [İzole 52388406235](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406235) 6/6 başarılı. Başlangıç tam paket kimliği 18091484131. [Ölçüm tabanı ve koşullar](REFERANS.md) kayıtlıdır. Önceki oyuncu testi için [52371071230](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52371071230) içindeki decfce1, dosya 18085653776 yükseltme girdisidir. Süresi dolduğunda aynı sürüm onarımı ayrı raporlanır.

[Ürün iş akışı](../../.github/workflows/lemmylevni-2.yml) test, karşılaştırma, WARP, Windows, iki model, ZIP bütünlüğü, PowerShell 5.1 kurulumu, x86/x64 açılışı sırasını korur. Üç açılış aynı dosya kimliği ve SHA-256 ile sınanır. `kopru32` ayrıca kurulu D3D9 ve D3D9Ex uygulamalarını sınar. Bu sayfadaki durumlar gönderim öncesi kayıttır. Her adımın güncel sonucu için aynı SHA’ya ait iş özetini kullanın.

<a id="kalan"></a>
## Kalan işler

Fiziksel RX 9070 XT ve oyun kaydı gerekir. Cronos’ta aynı rotayı aynı geçmişle FG kapalı ve XeFG 2×, 1440p ve 2160p deneyin. İlk dört kareyi ve hiç kapanmamış alanı gerçek ve ara karelerde ayrı karşılaştırın. CoD2’de ilk doğru NR ve üretilen kareye dönüşü gerçek çözünürlük geçişleriyle ölçün. Bu kontroller açıkken yayın kararı verilmez.

[ci]: https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/workflows/lemmylevni-2.yml?query=branch%3Awork%2Flemmylevni-2.1.22
[lab]: https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/workflows/deney222.yml?query=branch%3Awork%2Flemmylevni-2.1.22
[base]: https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406333

## Kaynaklar ve kapsam

- [Çalışma zamanları](RUNTIME.md) OpenNR 1.0.0, OpenSR 0.1.6 ve OpenFG 0.1.5 kimliklerini, lisansları, AMD uyumluluğunu ve yerel Vulkan yolunu kapsar. [Kararlılık](KARARLILIK.md) açılış, aygıt kaybı, günlük ve yığın çalışmasını açıklar.
- [Janblade başvuru kaydı](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/tree/9947f0b532a5b78ec2145d617aff97de6cc37a75) topluca taşınmadı. [#496](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/commit/8ac0b2e743ff7860220d0443aa62646aa907fc53) yalnız en az hedefli dinamik XeFG seçiminde uyarlandı. [#502](JANBLADE-502.md) araştırması ayrı tutuldu. [İlk ölçümlerden](DENEYLER.md) sonra [Boiling Filter](BOILING-FILTER.md) ve [Silver Optimized için #503](GHOST-503.md) ayrı seçenekler olarak eklendi. İkisi de varsayılan olarak kapalıdır.
- [XeFG sahne değişimi duyarlılığı](XEFG-SAHNE.md) son kullanıcı onayıyla yalnız Gelişmiş menüye eklendi. Otomatik seçimde eşik yazılmaz. Elle seçilen değer sonraki başarılı XeFG oluşturmasında kullanılır.
- [Sahne ölçümü ve çizgi](OLCUM.md) kapalı başlar. [Temizlik ve yükseltme](TEMIZLIK.md) iki kurulum mimarisinde dosya sahipliğini, korunanları ve boyutları ayırır. Önceki sürümlerdeki #500, #501, FFX liste ve kullanıcı DLL denetimlerini yeniden uygulamadık.

## Önceki 2.1.22 yerel kabulü

1. 2.1.21 ve aday CPU seçicilerinin 1.080 koşusunda 1.044 iz eşit. Hedef modundaki 90 senaryodan 60'ı 3× seviyesine çıktı. Önceki 36 takılmanın tamamı düzeldi. 120 Hz ve 116 FPS hedefinde beklemenin yarısı görünürken 10,6047 saniyede 3× ve 35,1297 saniyede 2× görüldü. Ağır yükte 15 dakikada dört deneme, dalgalı yükte yedi yükseliş ve altı düşüş var. Yeni uyku, sunum beklemesi ve 1× zorlaması yok.
2. `run.py` 36/36, `visual220.py` 277, `baseline217.py` 109, `smooth_lock.py` 142 dosya kontrolünü geçti. İncelenen farklar satır düzeyinde ters uygulanır. `retry222.py` izinsiz süre değişikliklerini reddeder. `latency219` için answer ve two olumsuz kontrolleri beklenen şekilde başarısız oldu. Sade shader, Silver modeli, renk ve gecikme tercihlerinde yeni ayar yoktur.
3. İki Türkçe hata kaynağı düzeltildi. Özet ve yol ayrıştırıcısı ile eski OPTISCALER öneki kültürden bağımsızdır. Windows PowerShell denetimleri tüm pakette Türkçe ve İngilizce doğrulama, x86 DX9 CoDWaW örneği, x86 DXGI / OpenGL, x64, model onarımı, kaldırma ve 2.1.19/20/21 geçişlerini kapsar. Geçmiş ZIP’ler tam SHA-256 ile kontrol edilir.
4. Sonuçlar aynı Git kaydındaki iki iş akışıyla eşleştirilmelidir. Birim, yazılımsal GPU ve gerçek kart düzeyleri ayrı tutulur. Gerçek RX 9070 XT, kullanıcının NVIDIA ağırlıkları ve oyun görüntüsü bu düzenekte yoktur. Cronos'taki önceki 3,00 ölçümü 2,00 tabanı olarak alınamaz.
