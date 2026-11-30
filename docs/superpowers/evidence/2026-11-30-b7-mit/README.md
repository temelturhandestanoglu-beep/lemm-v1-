# B7 — gömülü FFX kimlik başlığının MIT ağacına taşınması

## Değişiklik

`OptiScaler/dlssnr/backend/MochizukiNativeFfxScope.h`, kullanıcı iş emrindeki konuma, `third_party/mochizuki/windows/src/pe/nr_embedded_ffx_scope.h` yoluna taşındı. Lemmylevni katkıcılarını belirten MIT bildirimi ve `SPDX-License-Identifier: MIT` eklendi. Bildirimin altındaki özgün 539 bayt tabanla birebir aynı; işlevin veya dışa aktarım kimliği denetiminin davranışı değişmedi.

`nr_asi_main.cpp` ve `nr_asi_hudcap.cpp` yalnız yeni include adını kullanır. `NR_EMBEDDED_OWNER` koşulu korunur. Daniel taşıyıcı izolasyon fixture'ı yeni yardımcı dosyayı okur. Provenance yalnız iki include uyarlamasının hash/gerekçelerini ve yeni yerel yardımcı dosya kaydını günceller; 1991 resmi upstream dosyasının pin haritası ve `a0b75c37f9cb78d59fee830301607f1a5f72c875` kimliği değişmedi.

Tarihsel HF7 paketleyicisi `packaging/daniel_carrier/release.py` içindeki iki eski yol, o eski sürümün dondurulmuş kapsamını tanımlar. Bu tarihsel kapı değiştirilmedi; 1.1.3 paketleme yolu onu kaynak kapsamı doğrulayıcısı olarak kullanmaz. Güncel üretim include zincirinde eski başlık adına başvuru yoktur.

## RED

`tests/test_mochi_ffx_license113.py`, iki üretim dosyasının gerçek include satırını alır; gerçek C++ önişlemcisinin bağımlılık çıktısını ve derlemeyi denetler. Exact `13618158` tabanında iki önişlem ve iki derleme başarılıdır; iki davranış vakası yardımcı başlığın MIT ağacında olmaması ve MIT bildirimi taşımaması nedeniyle RED olur. Derleme hatası RED sayılmadı.

Korunan `IsPrivateNrCarrier` gövdesinin SHA-256 değeri:

`9a67ad133475bc524e83683d6bb7281769c00cc12753a69fcd2c96376047f845`

## GREEN ve kabul

İlk tam kabul **4/4 grup, 30/30 vaka GREEN**, 6,129 saniye; ikinci deneme kullanılmadı.

| Grup | Vaka |
|---|---:|
| Gerçek include/önişlem/derleme/MIT konumu ve değişmeyen gövde | 2 |
| Daniel taşıyıcı izolasyonu | 24 |
| Gömülü olmayan bağımsız tarayıcı | 1 |
| Upstream ve yerel uyarlama provenance | 3 |

Koşu boyunca 11.953 izlenen yolun önce/sonra kimliği değişmedi. Tam çalışma kaydı manifest SHA-256:

`fbcf597c76cb35505e0634f73d6364532b03b32e628012c9dc00cd126dfa6413`

Bağımsız incelemede Critical 0, Important 0. `acceptance-1.json`, gerçek komutları, zamanları, çıkış kodlarını ve günlük SHA'larını içerir. Bu madde **TAMAM** olarak kaydedildi. Bütün CPU grupları ve ürün derlemesi ortak D aşamasında çalıştırılacak; bu kabul ürünün derlendiği veya oyunda çalıştığı anlamına gelmez.

Windows, fiziksel GPU ve oyun testi yapılmadı. Daniel ikilisine veya başka bir vendor ikilisine değişiklik yapılmadı.
