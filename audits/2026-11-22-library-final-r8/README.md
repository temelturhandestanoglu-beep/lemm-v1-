# Lemmylevni 2.3.0 — bağımsız Library teslim bayt denetimi (22 Kasım 2026)

## Kaynak kimlikleri

Ürün kaynak commit'i: a0674f5098cbf20cd5b397abcad5d9c543c1c973. Kaynak tree: 8ff26438bf84fba914c7d16badcead78c9de30eb. GitHub 2.3 teslim checkpoint'i: 7cbab8e0fb591f0b1995b1f015da14c82787c43a. Bunlar aynı Git commit'i değildir.

Gerçek ChatGPT Library arşivlerinin baytları, önceden kaydedilmiş teslim SHA256 değerleriyle bağımsız kıyaslandı. Komut: python3 verify_final_23.py > ACTUAL-LIBRARY-RECEIPT.json. Son çıkış kodu 0. İlk katı denemede kaynak manifestinin alan adındaki tutarsızlık nedeniyle beklenen assertion failure elde edildi; aşağıdaki iki farklı hash ayrı doğrulanıp fark kayda alındı. Orijinal dosyalar değiştirilmedi.

- Ürün ZIP: 347284719 bayt, SHA256 e29512ca57df84f9009cb69aec5b9966ca8fec56a1d0af4e9c4afcdbd19dd509.
- Tam kaynak ZIP: 476540506 bayt, SHA256 1792435d89162a7b0ee1f257f6797d95d1e0004598a81ab1852747b2650b6bfb.
- Kanıt ZIP: 67731254 bayt, SHA256 6f8e38eab99bfc72741f6c08fe372a158744373860bcadbf21e3b9b315b0c0a6.

Üç ZIP'in toplam 2.208 + 8.754 + 5.149 üyesi de sıkıştırmadan açılarak CRC doğrulandı. ZIP Slip, tekrarlanan isim, case çakışması, aktif symlink, şifreli içerik saptanmadı. Kaynak ZIP içindeki 8.748 dosyanın tüm manifest boyutları ve SHA256 hashleri tek tek eşleşti. Manifest ve raporun teslim SHA256 hashleri ayrıca doğrulandı. Sonuç makine makbuzunda tutulur.

## Küçük ama gerçek metadata tutarsızlığı

Teslim RELEASE-MANIFEST.json içindeki source_manifest_sha256 alanı:
de49c5182cad2f6d5f390764254cd7c7a798d229b70e9a12326b17ec44276a2a

Oysa gerçek source/SOURCE-SHA256.json baytlarının SHA256 değeri:
bcb2eb41d4a95aedbbb4c967166dc00c06db38d1945f8be493a564e4b3dd7732

SOURCE-IDENTITY.json dosyasında ilk değer snapshot_digest, ikincisi source_manifest_sha256 olarak doğru ayrılmış. Dış doğrulayıcı release alanını doğrudan dosya hash'i kabul ederse yanlış hata verebilir. Paket hash bütünlüğü sağlam; bu bulgu oyun regresyonu değildir. Sabitlenmiş final arşiv/manifestini sessizce değiştirmeyin. Gelecek şemada source_snapshot_digest ve source_manifest_file_sha256 ayrı tutulmalı.

## Kapsam sınırı

Bu sadece **teslim edilen Library dosyalarının bütünlük denetimidir**. Yeni Windows/WARP CI, gerçek installer, RX 9070 XT, özel Daniel/NeuralHub modeli, gerçek oyun ara kareleri, FPS, latency ve ghosting kabulü yapılmadı. stable_release_accepted=false korunur. 2.3.0 final etiketi sadece teslim kimliğidir.

Üretim kaynakları, özel dosyalar, diğer aktif dallar ve eski kontrol noktaları değiştirilmedi; yeni ürün ZIP/release oluşturulmadı.

Referans: https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/7cbab8e0fb591f0b1995b1f015da14c82787c43a/development/2.3/final
