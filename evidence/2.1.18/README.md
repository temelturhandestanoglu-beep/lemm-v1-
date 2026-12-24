# Lemmylevni 2.1.18 · Kaynak ve test sonuçları

[Tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.18/Lemmylevni-2.1.18-Tam-Kurulum.zip) · [Sürüm notları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.18) · [Kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/4f4caf75cc7c102290cd331e74d5c32c5a9f095f) · [Yayın çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51662921592)

**[Derleme ve testlerde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51640513796) 14 işin tamamı geçti.** WARP denetimlerinden biri ilk denemede hata verdi. 2.1.18 paketinin fiziksel ekran kartında ve oyunda çalıştığı henüz doğrulanmadı.

## Paket kimliği

| Kayıt | Değer |
|---|---|
| Etiket ve sabit dal | `lemmylevni-2.1.18` · `kaynak/2.1.18` |
| Kaynak kaydı | `4f4caf75cc7c102290cd331e74d5c32c5a9f095f` |
| GitHub yayın ve dosya numaraları | `496593199` · `936683679` |
| ZIP | `Lemmylevni-2.1.18-Tam-Kurulum.zip` · 417.782.672 bayt |
| ZIP SHA-256 | `f2f120f0f3abd3eb7fe7f795ecaaa9c724c8fbc8675544bf11fe2e74cdbaffc8` |

İndirilen ZIP’in CRC denetimi geçti. `SHA256SUMS.txt` içindeki 1.739 dosya doğrulandı. İki Mochizuki modeli [2.1.17 Ekstrapolasyon](../2.1.17-ekstrapolasyon/README.md) paketiyle aynı. Önceki paketle 1.523 dosya aynı kaldı. Özet listesi dahil 82 dosya değişti, 135 dosya eklendi. Çıkarılan dosya yok. [İzin verilen farklar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/4f4caf75cc7c102290cd331e74d5c32c5a9f095f/tests/lemmylevni2/delta218.tsv)

## Doğrulanan davranışlar

- [4.608 profil denemesinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51640513796/job/159645465628) seçim, güç, kayıt ve yeniden açma sınandı. Ortak Hızlı ve eski Sade profilleri Sade ile açılıyor. Yeni kurulumda Gerçek geçişler seçili. Parlak kenar koruması yalnız Sade’de yeni kuralı kullanıyor.
- [Windows kurucu testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51640513796/job/159663471573) x86 ve x64’te temiz kurulum, 2.1.17’den yükseltme, geri dönüş, onarım ve kaldırmayı kapsıyor. Denetimler bilerek bozulan 25 paketi reddetti. Sistem, hata ayıklama katmanı ve 32 bit köprüyle açılış testleri de geçti.
- [OptiScaler #1379](https://github.com/optiscaler/OptiScaler/commit/be683657fe27881c91f7ed1d900cefa8e280c5bf) için eski kodda dar yığın testi başarısız oldu. [Windows denemesinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51640513796/job/159645525750) düzeltme sonrası dar ve normal yığın, iç içe çağrı ve istisna aktarımı geçti.

## Görüntü karşılaştırması

[Vulkan deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51640513796/job/159645523493) gerçek RenoDX kodunu, yazılım sürücüsünü ve yapay bir ağı kullandı. Ağ girdileri, geçmiş sıfırlama işaretleri ve RGB çıktıları bit bit eşleşti. Gerçek geçişler ve Ekstrapolasyon için referans [470134b9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/470134b9f015f512f67a7b077c7961140f268a57), Sade için [5dba0cd5’teki V3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5dba0cd57ce243dc2ac42d4a2297559881c7886e) idi.

Ayrı yerel denemede özel derlenmiş lavapipe üzerinde eğitimli büyük Mochizuki modeli kullanıldı. Sade 3,00 gücünde, 320 × 320 boyutunda dört karede beş ağ çağrısının giriş ve çıkışları, sıfırlama işaretleri ve son RGB kareleri V3 ile birebir eşleşti. Bu kısa deneme [5786ab30](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5786ab306631e7324c5387cec684c1f9da29b45f) üzerinde yapıldı. [Sonraki değişiklikler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/5786ab306631e7324c5387cec684c1f9da29b45f...4f4caf75cc7c102290cd331e74d5c32c5a9f095f) yalnız test ve iş akışı dosyalarında.

## Açık kalan WARP hatası

[İlk çalışmada](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51640513796/job/159634858418) `renk-sahne (2160)` işi durdu. Bu işin 97 × 65 boyutlu referans testinde D3D12 doğrulama katmanı ton eşlemenin `Down` adımında iki dokunun yazma durumuyla ilgili 1358 hatası verdi.

[Aynı kod ve test ayarlarıyla tekrarda](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51640513796/job/159645463536) doğrulama açıkken 96 kare geçti. Hatanın nedeni belirlenemedi. Tekrarın geçmesi sorunun giderildiğini kanıtlamıyor.

## Önceki test paketinin ölçümleri

[24 Aralık oyun kaydı](../2.1.17-sade/oyun-analizi/24-aralik.md) yalnız `5dba0cd5` paketine ait. RX 9070 XT, 1440p ve Sade V3 3,00 kullanıldı. Gerçek FPS, kare üretiminden önceki hızı gösteriyor.

| Oyun | NR süresi | Gerçek FPS | Kare üretimi |
|---|---:|---:|---|
| World at War | 13,2 ms | 60–62 | XeFG 3× |
| Cronos | 5,5 ms | 51 | Kapalı |

[Önceki yazılımsal testte](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/f8ceb5e4eb660f53576ce871d9aca957a57d6743/arastirma/genel/GENEL-SONUC.md) 2,00 ve 3,00 güçte çizgi izi Sade için 1,06 ve 1,10, Ortak Hızlı için 2,34 ve 2,78 çıktı. Düşük değer daha iyi. Koyu yüzeyde gri şerit ve ani ışıkta yeşilimsi leke görülebiliyor. 2.1.17 ile aynı sahnede FPS karşılaştırması yapılmadı.
