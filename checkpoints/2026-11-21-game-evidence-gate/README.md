# Lemmylevni 2.0 — Oyun testi kanıt bütünlüğü (izole, ürün dışı)

Bu kayıt bir ürün sürümü değildir. Amaç, oyundan gelen mevcut OyunTesti.1 JSON'unun yanlışlıkla "tüm özellikler çalışıyor" diye kabul edilmesini önlemek için kullanılabilir bir tanı doğrulayıcısı ve doğrudan gerçek üretim GameTestJson() başlığından üretilen karşılaştırma fixture'ı saklamaktır.

## Kaynak ayrımı

- Son bilinen tam ürün kontrol noktası: üretim 0682aaf702b94386e37fbe94720b37cd69c7f7ad, tree f644d8640f68550d35feaeda20dc6502c3995261, 8.572 kaynak dosyası. Ürünün bu sürümündeki tam CPU 13/13 ve yalnız değişen core'un PE çapraz derlemesi daha önce ayrı kanıtla doğrulandı. Bu çalışmada tekrar koşulmadı.
- Bu izole tanı diff'inin tabanı: eski bağımsız tam kaynak 1005060dda55b2422bcc6be60dca8e52fd9b04e8, tree 9bfbc32d080ad2cbc09c301ff4ec387e88a9eee8. ZIP SHA256 31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab; restore.py 8.543 dosyayı doğruladı, git fsck başarılı.
- Yerel izole tanı commit'i: 6cfbf6294a664b2a8c1a9ed821a549aeb47ed9fc, tree 517a8ff073506692a471bd6d393fe473a6e2bd81, dal automation/20261121-run3-game-evidence-gate.
- Patch SHA256 b991e3748c83693cb302586768935464941e8784af9c85ec6dcf31adb60fc763. Patch, önceki 1005060 tabanına altı yeni dosya ekler. Bu altı dosya current 0682aaf ürününe uygulanmış veya o kaynak üzerinde test edilmiş değildir.
- Kullanılan üretim şema başlığı OptiScaler/diagnostics/GameTestReport.h ve FrameDropTrace.h: 1005060 bazında gerçek fonksiyon derlendi; 0682aaf checkpoint'indeki 80 değişen dosya listesinde GameTestReport yer almaz. Bu bir tam yeni kaynak derlemesi değildir.

## Yeni test ve gerçek bulgu

- İlk elle oluşturulmuş JSON fixture'larına göre yedi Python testi geçti, ama yeni doğrulayıcı gerçek C++ GameTestJson çıktısındaki bool/sayısal ayrımını yanlış bildi.
- Gerçek kaynak başlığından üretilmiş XeFG JSON'da temiz_ornek=true ve kapsam_eksikleri=[] iken ilk taslak yanlış reddetti: bitiste_eski bool, Daniel üretim/sunum gözlemleri doğal sayıdır.
- Düzeltilmiş tanı aracı + 7 diğer Python testi + bir test içinde iki ayrı üretim başlığı C++ fixture senaryosu aynı izole ağaçta geçti: unittest 8/8, proses exit 0; C++ -std=c++20 -O1 -Wall -Wextra -Werror, gerçek GameTestJson() gövdesini derledi.
- XeFG örneği sadece session_telemetry_usable=true; gerçek GPU/kare sunumu ve ürün kabulü false. Daniel örneği hem session_telemetry_usable=false hem ngx_evaluate_success_only; native Evaluate de gerçek ara kare kanıtı değildir.
- Başlangıçta testin istemeden kaydettiği __pycache__ dosyaları yerel commit'ten temizlendi; .gitignore eklendi; ilk ara commit final kanıt değildir. Son diff --check başarılı, çalışma ağacı temiz.
- Windows 11 / RX 9070 XT, vendor model, özel NeuralHub host, gerçek oyun, frame scanout, FPS, gecikme ve ghosting bu turda çalıştırılmadı.
- Hiçbir ana üretim dosyası, mevcut özel host/model, ana dal, workflow, paket, release değiştirilmedi veya yüklenmedi.

## Tekrar üretim

Bu GitHub kontrol noktası içindeki source/* dosyaları tam kaynak deposundaki tools/game_evidence_gate/ altına konulur; GameTestReport.h başlığı bulunduğunda:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/game_evidence_gate -p 'test_*.py' -v
python3 tools/game_evidence_gate/verify_session.py OyunTesti.json --out OyunTesti-kapsam.json
```

Test ve script herhangi bir GPU işi yapmaz, varsayılan ürün kabulü sürekli false; exit 0 yalnızca telemetri uygunluğu anlamındadır. Gerçek kabul için bağımsız OS sunum/görüntü, tam SDK zinciri ve fiziksel RX9070XT oyun testleri gerekir.

## Uzak dosya bütünlüğü

Aşağıdaki dosyaların uzak Git blob kimliği, orijinal izole yerel commit'in Git blob kimliğiyle karşılaştırılıp birebir eşleşti:

- source/verify_session.py: 4856dc36a433f9370fe63c93f081b76bef5577fc
- source/test_verify_session.py: 1231fefa5094d4b7a67d0645bf90220651c30cfb
- source/real_report_fixture.cpp: 8ea3c9880f35709e79e839ff5b429899d636cb11
- source/README.md: 9fc74757e5a62087f72c314008ea730959c61fcd
- source/RED-GREEN.md: b825fb1b0db383aa6dce61e6dfbe75e3021d430e

Oyun kabul koşulu değişmedi; release yasak.
