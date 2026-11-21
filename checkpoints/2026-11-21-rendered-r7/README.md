# R7 — görüntü üreten Daniel entegrasyonunda zincir ömrü

Son başarılı Windows koşusu: [44894733399 / job 136817853089](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44894733399/job/136817853089). Çalıştırılan CI commit'i `5c387b7cf2886889283a128d6db16fbd41ff0275`.

R7, R4'ün sabitlenmiş üretim koduyla görüntü üretme yolunu R6'nın tekrar eden kaynak ömrü senaryosuyla birleştirir. A'nın C++ nesnesi ve sahip olduğu grafik kaynakları tamamen bırakılır; B kendi kuyruğuyla üretime devam eder; A yeniden açılır. Eski üretim ve R3–R6 test dosyaları değişmedi.

Bu kontrol noktası **test kaynağı ve ham kanıt** içindir. Windows Server 2025 / WARP ve deterministik NGX test arka ucu kullanıldı. Özel Daniel/NeuralHub host/model, gerçek oyun, fiziksel AMD GPU ve ekranda görülen ara kare kabulü bu koşuda çalıştırılmadı. Ürün paketi veya release içermez.

## Sonuçlar

| Ölçüm | Kısa test | Uzun oturum |
| --- | ---: | ---: |
| Döngü | 12 | 1.803 |
| Kaynak kare / grup | 40 | 6.008 |
| Sentetik ara kare | 117 | 17.577 |
| Görüntü sunumu | 157 | 23.585 |
| Native Present, TEST dahil | 172 | 25.539 |
| A/B boyut değişimi | 6 / 4 | 901 / 601 |
| A tamamen bırakıldıktan sonra B'nin devamı | 3 | 450 |
| Tam kare kaydı | 10 | 0 |
| Süreç sonucu | exit 0, zaman aşımı yok | exit 0, zaman aşımı yok |

Uzun oturumda ilk ve son tamamlanan döngü arası 307,653600 saniye; ilk döngüden sonraki doğrulanmış grup işi 300,083856 saniye; süreç 307,738 saniye. Kaynak kapatma/yeniden açma ve gruplar arasındaki beklemeler ikinci süreye eklenmez. Test, iki süre koşulunu sağlayan ilk döngüde durdu.

`report.html` bütün görselleri içinde taşır. 2×–6× seçicisi kaynak ve ilk sentetik kareyi yan yana gösterir. Grafikler ham izdeki tüm grup sürelerini kullanır. `RESULTS.md` kapsamı ve başarısız denemeleri; `summary.json` ayrıntılı ölçümleri; `independent-native-review.json` gerçek kayıtta yapılan dört olumsuz kontrolü açıklar. `reviews/` önceki inceleme aşamalarının tarihsel notlarını korur; güncel kabul sonucu `RESULTS.md` ve yerel tekrar denetimi makbuzlarındadır.

## Tam geri kurma

Bu dalı LF/CRLF dönüştürmeden edin; Git için `core.autocrlf=false` kullan. Depo kökünden, yeni bir çıktı dizini vererek çalıştır:

```bash
python3 -B checkpoints/2026-11-21-rendered-r7/replay.py \
  --out ../r7-replayed \
  --manifest-sha256 885ad7abd7572ac1a18537ad8f80d18139d55ee621f14f9db92d5e123e2ccb7c
```

Betik 64 kaynak girdisinin boyut/SHA256 değerini kontrol eder; üç denemenin 12 günlük parçasını birebir birleştirir; başarısız ikinci denemenin 22 dosyasını ve başarılı üçüncü denemenin 28 dosyasını geri kurar. Son koşunun smoke/soak kayıtları, süreç makbuzları ve on tam PPM görüntüsü tekrar doğrulanır; yeni bir `report.html` ile `REPLAY.json` üretilir. Yeni Windows veya GPU çalıştırılmaz.

Üçüncü ham günlük 2.352.155 bayttır; SHA256 `c3554fcca3167ee29ec2f59eadc8516afe0afa4700e99811054e0240bc056c53`. Günlükteki bir taşıma satırının zaman damgasından önce UTF-8 BOM bulunur. Geri kurma aracı ham günlüğü değiştirmez; yalnızca bu üç önek baytı, türetilmiş taşıma metninden çıkarır ve konumunu/özetini makbuza yazar. Payload, gzip, dosya boyutu ve SHA256 denetimleri aynen uygulanır. Kaynak CI'daki orijinal geri yükleyici değiştirilmedi.

Başarılı koşunun 28 ham dosyası 28.809.104 bayttır. PE dosyaları aktarılmadı; binary SHA256 değerleri yalnızca Windows koşucusunun makbuzlarıdır. Burada yeniden binary hash hesaplandığı iddia edilmez. Actions artifact kotası doluydu; kayıpsız kanıt bu günlük parçalarında korunur.

## Tanı kaydının sınırı

Tüm zincirler yok edildikten sonra, cihaz yaşarken D3D12 ve DXGI ciddi hata/kayıp sayaçları sıfırdı. Bu sınıra kadar filtreden bağımsız D3D12 callback'i etkindi. Uzun oturumun filtre dışı ileti sayısı 95.049 idi. Cihaz bırakılınca DXGI anlık görüntüsünde bu sayı 0 oldu; düşüşün iç nedeni ölçülmedi.

Cihaz sonrası kayıt yalnızca o anda görünür kuyruğu gösterir. Ölmüş D3D12 üreticisinin geçmişini sakladığına veya cihazın son bırakılma aralığındaki bütün D3D12 iletilerinin gözlendiğine dair kanıt değildir. Sonraki sıfır, önceki denetimin yerine geçmez. Her iki gözlem ve `postDeviceSnapshotOnly` / `counterDecreaseObserved` alanları korunur.

## Kaynak kimlikleri ve önceki kanıt

- Üretim pin'i: `0682aaf702b94386e37fbe94720b37cd69c7f7ad`; üretim tree: `f644d8640f68550d35feaeda20dc6502c3995261`.
- R7 CI parent: `1d3ea49c8588c1997c3ec8bcc8fd843b7113b748`.
- Son CI kaynak mührü: `67ddca890abc88a4db13326deb94731127418bb0d641949342172bf867b9ccf2`.
- Bu deponun kökü bir CI barındırma ağacıdır; tam üretim kaynağı diye kullanıp ürün derleme. Asıl üretimin geri kurulması için [0682aaf kaynak kontrol noktası](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/0ced50df704535893b79f69662dcd7cbc8154a9d/checkpoints/2026-11-21-fsr-native-models) yönergesi geçerlidir.
- [R6 ham kanıt kontrol noktası](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/52d5c15fda0f4292e089371bf63802782c13886a/checkpoints/2026-11-21-lifecycle-r6) ayrı ve değişmeden korunur.

Windows 11 / RX 9070 XT / değiştirilmemiş özel NeuralHub v0.10.0-pre.1 host/model / gerçek oyun / fiziksel ekranda üretilmiş kare kabulü açıktır. WARP sürelerinden oyun FPS'i, gecikme veya model kalitesi sonucu çıkarılmaz.
