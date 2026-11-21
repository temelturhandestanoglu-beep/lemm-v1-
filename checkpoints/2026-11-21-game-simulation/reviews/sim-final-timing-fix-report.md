# Seri Present zaman denetimi

- Çalışma ağacı `lemmylevni-sim-finalfix`. Dal `simulation/final-timing-audit-20261121`.
- Temel `dc62920a5bff8eb5d5e53869b7fcd6869f4c7ed6`. Düzeltme `423e4da1ecf1fca4997cf901b9151cb4f1632e28`.
- Değişen dosyalar `native/verify.py`, `native/test_oracle.py`, `report/build.py` ve `report/README.md`. Sürücü ve dondurulmuş R3 yükü aynı.

Her tamamlanmış grupta olası en erken çağrı bitişi, grup başlangıcından
başlar. Her görüntü Present çağrısı için önceki hesaplanan bitiş ile
son görüntü/yakalama olayının milisaniye alt sınırından büyük olan
değere `wrapperUs` eklenir. Sonuç, grup bitişi ve Present olayının
milisaniye üst sınırından küçük olana sığmalıdır. Tam grup bütçesi,
50 ms başlangıç hedefi, idle, tampon, kaynak ve fence denetimleri korunur.

Rapor ilk olarak orijinal dondurulmuş doğrulayıcı ile hosted kayıtları
tam eşler. Doğrulanmış dört ham izi güncel yerel native oracle ile
ikinci kez yürütür. Süre hesaplaması, görüntü dönüşümü ve yayımlama bu
geçişin sonrasındadır. JSON özeti `source.nativeVerifierSha256` ile
orijinal doğrulayıcıyı, `timingAudit.verifierSha256` ile gerçek yerel
denetim kodunu ve her denetlenen iz için SHA-256 ile grup/görüntü sayısını
kaydeder. Dondurulmuş R3 doğrulayıcı özeti
`178d50ac1067c0062b6126e68815eb3c880fb3ae8a34779bc25e6c0aea95769c`.
Güncel zaman denetimi özeti
`d36bba0146fa7f208b39f1378eac1dd0bc9f0f013206b77e7a78decce2359092`.

## Komutlar ve sonuçlar

- `python3 -B tests/game_simulation/native/test_oracle.py SoakEvidenceControls.test_serial_present_clock_bucket_bounds SoakEvidenceControls.test_serial_present_clock_fractional_group_end`. Düzeltme öncesi kod 1. Bir mikrosaniye taşan çağrılar kabul edildiği için iki test kırmızıydı. Düzeltme sonrası sınırdaki bitişler kabul edildi ve bir mikrosaniye taşan kayıtlar reddedildi.
- `python3 -B tests/game_simulation/native/test_oracle.py`. Kod 0, 11/11.
- `python3 -B ../sim-final-timing-r2-regression.py`. Düzeltme öncesi kod 1, dondurulmuş ve güncel oracle yeniden özetlenmiş bozuk R2 kopyasını kabul etti. Düzeltme sonrası kod 0, gerçek orijinal iz kabul edildi ve yalnız kopyadaki değişiklik reddedildi. En erken 440.000 µs, izin verilen son zaman 420.381 µs.
- `python3 -B ../sim-final-timing-report-regression.py`. Kod 0. Yalnız geçici R3 negatif test kopyasında bozuk süre ve karşılık gelen test özetleri kullanıldı. Dondurulmuş hosted karşılaştırması geçti. Güncel denetim en erken 389.000 µs ve en geç 384.814 µs ile reddetti. Çocuk CLI kod 1 döndürdü ve çıktı dizini oluşmadı.
- `python3 -B tests/game_simulation/ci/test_transport.py`. Kod 0, 6/6. Mevcut rapor inceleme regresyonları yeni çalışma ağacında kod 0, 6/6. Gerçek R1 eksik kanıtı yine reddedildi.
- `git diff --cached --check`. Kod 0, commit sonrası çalışma ağacı temiz.

Gerçek Windows R3 çıktısı aşağıdaki komutla işlendi. Kod 0, her iki
orijinal hosted kayıtla tam eşleşme ve dört güncel oracle denetimi
gerçekleşti.

```sh
python3 -B tests/game_simulation/report/build.py \
  --evidence ../simulation-native-r3/evidence \
  --native-verifier ../simulation-native-r3/frozen-payload/ci/game-simulation/verify.py \
  --out ../sim-final-timing-check.wdcJ6Q/report \
  --timeline ../simulation-integrated-timeline-21/results.json
```

Uzun oturumda 300.054,716 ms tamamlanma aralığı, 4.205 grup ve 16.820
görüntü Present çağrısı denetlendi. Oyun akışı 8 grup ve 29 görüntü,
erken çağrı 1 grup ve 2 görüntü, hata enjeksiyonu 2 grup ve 4 görüntü
içeriyordu. Gerçek raporun HTML ayrıştırma kontrolü beş çarpanı ve on
gömülü PNG'yi buldu. On PNG'nin tüm RGB baytları, doğrulanmış P3
dosyalarıyla bire bir eşleşti. Tarayıcıda görsel kontrol bu görevde
çalıştırılmadı.

## DXGI denetim kapsamı

`a1a17723bac17590368a17a32616d032696bfc37` yalnız rapor şablonuna ve
README'ye kapsam cümlesini ekledi. DXGI denetimi kuyrukta saklanan
iletilerle sınırlı. Silinen ileti sayısı bu kayıt biçiminde ölçülmedi.
R3 uzun oturumunda kuyrukta 1.024 ileti saklandı. Tümü 820 kodlu
uyarıydı. D3D12 canlı callback kaydı, ağır hata için sıfır bildiriyordu.

Yukarıdaki R3 komutu `--out ../sim-final-timing-check.wdcJ6Q/report-scoped`
ile yeniden çalıştırıldı. CLI kod 0, önceki özet tam bayt eşitliğiyle aynı
ve HTML'deki tek değişiklik görünür DXGI kapsam cümlesiydi. Son çıktı
`/workspace/scratch/3c3b899aa66a/sim-final-timing-check.wdcJ6Q/report-scoped`.
HTML SHA-256 `af55123cc2aaeb22a33e7ae08bb0e15985620b67146122e3a365bffae8e279e7`.
JSON SHA-256 `ce93814136b9ee40eecba09df96ba8c98be86ad026f5a05a6701e9c9f16f4364`.
