# Lemmylevni — 21 Kasım 2026 simülasyon kontrol noktası

Bu kayıt kaynak kodu, test düzeni, gerçek Windows çalışma kanıtları ve raporu içerir. Ürün paketi veya final sürüm değildir. Önce [RESULTS.md](RESULTS.md), ardından çevrimdışı [report/report.html](report/report.html) ve makinece okunabilen [report/summary.json](report/summary.json) incelenebilir.

## Kesin kimlikler

| Katman | Kimlik |
| --- | --- |
| Üretim tabanı | `0682aaf702b94386e37fbe94720b37cd69c7f7ad` |
| Bu kaynak kontrol noktası | `a859818e466670a526d043bd8ad7ba9f645f7569` |
| Kaynak ağacı | `972887c0a4e42d395cd4ec371de1cf292b003272` |
| Windows R3'te çalıştırılan simülasyon kaynağı | `dc62920a5bff8eb5d5e53869b7fcd6869f4c7ed6` |
| R3 hosting commit'i | `fa13bd844514fdb43e6a4f6bd80723ad7127a54f` |
| R3 koşu / iş | `44855582967` / `136696879053` |
| Orijinal dondurulmuş doğrulayıcı SHA-256 | `178d50ac1067c0062b6126e68815eb3c880fb3ae8a34779bc25e6c0aea95769c` |
| Ek yerel zaman denetimi SHA-256 | `d36bba0146fa7f208b39f1378eac1dd0bc9f0f013206b77e7a78decce2359092` |

R3; 300,054716 saniyede 4.205 grup, 4.205 kaynak kare ve 12.615 sentetik ara kare tamamladı. 16.820 görüntü DXGI'ya kabul edildi. 2×–6×, resize, küçültme/geri açma, TEST, kilit reddi, hata kilidi ve A kapanırken B'nin devamı sınandı. Beş çarpanın on tam görüntüsü piksel piksel doğrulandı. CPU zaman çizelgesinin 162 olayı ve 17.065.000 sanal mikrosaniyesi ayrı kanıttır.

R1 ve R2 başarısız kayıtları silinmedi. R2'nin GPU işi sürerken kaynak bırakma hatası owned test sürücüsünde giderildi; R1'in hangi çağrıda sonlandığı bilinmiyor. Üretim kodu bu simülasyon çalışmasında değiştirilmedi.

D3D12 canlı ciddi hata takibi ve saklanan DXGI kayıtları hata bildirmedi. DXGI'nin son 1.024 iletisi saklanmış, silinen ileti sayısı kaydedilmemiştir. Kayıpsız sıfır DXGI hatası iddiası yoktur. Windows WARP, gerçek özel Daniel host/model, fiziksel RX 9070 XT, Windows 11 oyunu ve fiziksel ekranda görünme kabulü ayrı kalır. Yeni ürün ZIP/release yayımlanmaz.

## Kaynağı yeniden kurma

`source-checkpoint.json`, daha önce mevcut olan `Lemmylevni-2.0.0-Tam-Kaynak.zip` tabanından sonraki 33 commit'in tam Git kimliklerini ve yamalarını taşır. Yeni bir ZIP oluşturulmadı. Taban arşivinin SHA-256'sı `31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab`.

```sh
python3 -B verify-restoration.py \
  --archive /path/to/Lemmylevni-2.0.0-Tam-Kaynak.zip \
  --checkpoint source-checkpoint.json \
  --sha256 2b3ebc34c35bc076af69d16478740dfa3850c46fa5105d3b9f89353306144883 \
  --work /path/to/NEW_RESTORATION_DIRECTORY \
  --record /path/to/NEW_RESTORATION_RECORD.json
```

`restoration-verified.json` başarılı bağımsız denemeyi kaydeder. Başlangıçta 33 hedef commit yoktu, başka Git nesne deposuna bağlantı yoktu. Sonuçta 8.610 dosyanın bütün SHA-256 değerleri ve kipleri, tam commit/ağaç kimlikleri ve `git fsck --full --strict` doğrulandı. Bu işlem yeni test çalıştırdığını iddia etmez.

## Windows metin kanıtını yeniden açma

Üç koşunun her birinde `native/rN/job.log`, tam metin kanıtını sıkıştırılmış ve hash'li aktarım satırlarıyla taşır. Bu kod/metin aktarımı ürün arşivi değildir. PE dosyaları dışarı alınmadı; CI'daki hash kayıtları korunur. R3 için:

```sh
python3 -B native/r3/frozen-payload/ci/game-simulation-tools/restore_evidence.py \
  --log native/r3/job.log --out /path/to/NEW_R3_EVIDENCE

python3 -B /path/to/RESTORED_SOURCE/tests/game_simulation/report/build.py \
  --evidence /path/to/NEW_R3_EVIDENCE \
  --native-verifier native/r3/frozen-payload/ci/game-simulation/verify.py \
  --out /path/to/NEW_REPORT \
  --timeline timeline/seed21/results.json
```

R3 aktarımı 37 UTF-8 metin dosyası ve 23.814.331 bayttır. Ham günlük SHA-256'sı `67b8185ad3570f25cf994725bfae4e005f70b2dd997900c76b7260d0e13549de`. Hosted kayıtla ilk karşılaştırma orijinal dondurulmuş doğrulayıcıyı kullanır. Güncel doğrulayıcının ek seri çağrı denetimi farklı kod hash'iyle ayrıca kaydedilir. Gerçek 16.855 görüntü çağrısı bu ikinci denetimden de geçti.

Tam rapor, başarısız R1 veya R2 kanıtıyla üretilemez. R3'teki bir zaman kaydını bozup hash'ini ve eski kabul kaydını yeniden oluşturan negatif deneme de yeni denetimde reddedildi. HTML ve JSON birlikte ve ancak tüm kontrollerden sonra oluşturulur.

## Devam işi

Mevcut iki saatlik görev 22 Kasım Pazar 18.30 Europe/Belgrade'de bitecek şekilde etkin. En güncel Notion üst kaydı daha sonraki sonuçları gösterebilir. Sıradaki somut çalışma; DXGI ciddi ileti depolama filtresini ve silinen ileti sayacını eklemek, ardından aynı gerçek senaryoyu bir yeni kaynak kimliğiyle doğrulamaktır. 1.024 uyarıyı sonradan silerek temiz koşu gösterme. Üretim ve özel host/model dosyalarına dokunma. Daha sonra ihtiyaç kanıtlanırsa art arda resize/retire/yeniden oluşturma gibi yeni ömür senaryolarını seç; aynı başarıyı yalnız sayı artırmak için tekrarlama.

Kaynak, rapor ve senaryo değişikliklerinde bağımsız inceleme ve tam metin kanıtını koru. Fiziksel donanım/özel model kabulü olmadan sonuçlara kararlı/final etiketi verme veya ürün ZIP'i yayımlama.

- [Windows R3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44855582967)
- [Özel çalışma rehberi](https://app.notion.com/p/414ce7dda3a8816eb98df8986c870941)
- [Özel kanıt günlüğü](https://app.notion.com/p/41ace7dda3a8817db1c7d5dc3291645d)
