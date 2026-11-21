# Lemmylevni 2.0 — Windows R5 ciddi DXGI mesajı pozitif denetimi

21 Kasım 2026. Bu özel dizin yalnız test ve kanıt içindir. Yeni ürün, installer, ZIP, release veya kararlı/final sürüm değildir. Üretim commit'i 0682aaf702b94386e37fbe94720b37cd69c7f7ad ve kullanıcı/NeuralHub dosyaları değişmedi.

## Neden gerekliydi?

Başarılı R4 WARP koşusunda DXGI filtre geri okuması, ciddi hata kaydı olmaması ve sıfır kayıp sayaçları kanıtlandı. Ancak filtre gerçekten ERROR/CORRUPTION mesajlarını geçiriyor mu, yanlış ayarlanırsa bu açıkça görülebilir mi sorusu bağımsız test edilmemişti. R5 bunun için ayrı test EXE'sinde gerçek Windows IDXGIInfoQueue API'siyle kontrollü mesajlar ekledi. Gerçek oyun, vendor/NeuralHub modeli veya fiziksel RX9070XT kullanılmadı.

| Windows native senaryo | Ölçülen sonuç | Çıkış |
| --- | --- | --- |
| pass: ERROR+CORRUPTION izinli, WARNING engelli | Ciddi iki mesaj gerçekten geri alındı; stored=2, allowed=2, denied=1, discarded=0 | 0 |
| deny-serious: kasıtlı yanlış WARNING-only filtresi | stored=1 WARNING, iki ciddi mesaj reddedildi | 17, beklenen negatif |
| overflow: depolama sınırı 1 | allowed=2 fakat stored=1, discarded=1. DXGI en yeni CORRUPTION kaydını tutup önceki ERROR kaydını attı | 17, beklenen negatif |

Bağımsız Python oracle üç gerçek Windows makbuzunu 3/3 kabul etti ve on bozuk makbuzu 10/10 reddetti. Ayrıca tamamlanmış ham CI logundaki üç native çıkış, JSON ve sayaçların tamamı ikinci bir okuma mantığıyla karşılaştırıldı. Bu mesajlar kendimizce enjekte edilen kontrollü test mesajlarıdır; gerçek bir oyunun sürücü ERROR/CORRUPTION kaydı değildir.

## Kesin kaynak ve loglar

- Dondurulmuş R4 CI tabanı: ba5ae8750f736d02a02e629736ded2c8bc495d4f.
- Test edilen R5 CI commit: 2a44a22db75b0760f2752066cefaf28f9ce31dfa.
- İzole test dalı: ci/lemmylevni-20-dxgi-positive-canary-20261121-r5.
- R4'e göre yalnız üç yeni dosya: .github/workflows/lemmylevni-dxgi-canary-r5.yml, ci/dxgi-canary/dxgi_canary.cpp, ci/dxgi-canary/verify_canary.py.
- [Gerçek Windows R5 koşusu 44880759670, completed/success](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44880759670), job 136775312837; Windows Server 2025, Windows NT 10.0.26100.0, MSVC 14.52 / VS 2026.
- [VALIDATION.json](VALIDATION.json): Üç gerçek makbuz, çıkışlar, source/binary SHA256, 11 çıktının hashleri ve kabul sınırları.
- [Tam decoded job.log](windows/run-44880759670/job-136775312837.log): Git blob SHA1 645b88ee03583492c3edc242a1cacf64a17ea154; GitHub'dan geri okunan metin connector job loguyla bayt düzeyinde karşılaştırılarak eşleşti.

Bu GitHub dalı, test/CI kaynak alt kümesinin saklandığı daldır; ürün kodunun tam deposu diye derlenmemelidir. [Ürün kaynağı 0682aaf için ayrı geri kurma checkpoint'i](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/0ced50df704535893b79f69662dcd7cbc8154a9d/checkpoints/2026-11-21-fsr-native-models) kullanılmalıdır.

## Korunan başarısız denemeler

- [44880509813](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44880509813): İlk exit91; stderr henüz ihraç edilmemişti; kabul yok.
- [44880591192](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44880591192): Gerçek DXGI SetMessageCountLimit çağrısında ALL producer için E_INVALIDARG 0x80070057; producer-specific DXGI kullanılarak düzeltildi.
- [44880680080](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44880680080): Native pozitif kontrol geçti, fakat kapasite 1 iken en yeni CORRUPTION saklandığı için ilk oracle eski ERROR kaydı beklentisini reddetti. Oracle, Native kayıp ve mesaj sıra kanıtına göre düzeltildi.
- [44880759670](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44880759670): Tam positive/negative native ve oracle success.

## Kapsam sınırı

Bu hedefli Windows DXGI API testi, R4'ün 300 saniyelik game-loop simülasyonunun tekrarı değildir. Gerçek NeuralHub modeli, oyun FPS/gecikme/ghosting, D3D12 kuyruk yaşam döngüsü veya ekrana fiziksel ara kare sunumu kanıtlamaz. Sıradaki somut ve farklı risk, tekrarlayan resize/retire/reopen altında kuyruk/fence ve COM kaynak bırakma doğrulamasıdır. Üretim, özel host, model, oyun ve kullanıcı ayarları değiştirilmedi. Gerçek Windows 11/RX9070XT/oyun kabulü tamamlanmadan ürün ZIP'i veya final/release yayımlanmaz.
