# Lemmylevni 1.04 rc1 — deneme adayı kaynak kaydı

Kullanıcı 27 Kasım 2026 tarihinde deneme paketinin teslimini istedi. Bu kayıt adayın kaynak korumasıdır; ürün ZIP teslimi veya fiziksel oyun başarısı kaydı değildir.

Kaynak: `fab212075782a749a39608a410ffc29a0f935253`. Önceki tam kaynak: `1eb4c77e1252eed6b360142b54aef11b9c1fcfca`. Üretim C++ kodu, model, kalite ve kullanıcı ayarları değişmedi. Dört belge yeni deneme iznine göre güncellendi ve günlük inceleme belgesi paket rotasına eklendi.

CHECKPOINT.json önceki özel kaynak kaydını ve gereken Git bundle önkoşulunu belirtir. source.bundle.b64 bu önkoşulun üzerindeki gerçek Git nesnelerini içerir. SOURCE.json tam kaynak ağacının kimliğidir; CHANGES.patch okunabilir farktır. SHA256SUMS.txt bu klasörün UTF-8 dosyalarını doğrular.

## Geri yükleme

Önce belirtilen 1eb4c77 temelini önceki kaynak kaydından geri yükleyin. Temiz temel checkout içinde source.bundle.b64 dosyasını Base64 çözüp source.bundle olarak kaydedin; çözülen dosyanın SHA-256 değerini CHECKPOINT.json ile karşılaştırın. Ardından `git bundle verify source.bundle`, `git fetch --no-tags source.bundle HEAD` ve `git checkout --detach fab212075782a749a39608a410ffc29a0f935253` komutlarını kullanın. Son kaynak kimliğini SOURCE.json ile karşılaştırın; tam Git geçmişi 335 commit'tir.

Windows hedefli derleme Windows işletim sistemi veya GPU çalışması değildir. XeMFG FPS ve Black Flag Daniel NR çıktısı için fiziksel kabul ölçülmemiştir; stabil final statüsü yoktur.
