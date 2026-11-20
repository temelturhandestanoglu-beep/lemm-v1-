# Lemmylevni 2.0 profil tercihi devam kaydı

Tam üretim kaynağı `a7629f2a347b798b859a03c217f78bda9efd4131`, tree `8021f906974c045d8b7d34d722fb89efdadc2c16`, 8560 takipli dosya. Kanonik kaynak manifesti SHA-256 `075b8474aed23da86f043b21888d4f5e57d82e9e46f2c141c2bd81db7643c3d4`. Bu klasör özel geliştirme devamı için kaynak ve kanıt tutar.

## Düzeltme ve kanıt sınırı

Normal profil kaydet/yükle/geri al zinciri `Optimized` tercihini artık taşır. Eski profilde bu anahtar bulunmuyorsa mevcut tercih devralınır; açık false değeri uygulanır. Model adı standartlaştırılırken tercih ayrıca yazılır. Saklanan tercih, o anda çalışan modelden ayrı korunur. Mevcut varsayılan dosyalar ve özel Daniel host/model dosyaları değiştirilmez.

`historical-red/profile-optimized/` içindeki önceki `7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c` probu derleme çıkışı 0 ve regresyon çıkışı 17 ile tercihin kaybını göstermişti. `regression-closure/probe-green/` altında **aynı prob kaynağı**, bu yeni kaynağın üretim başlıklarıyla derlenip çıkış 0 verdi. Probun değişmediği, bağımlılıkları ve günlükleri SHA-256 ile bağlıdır. Bağımsız inceleme ve yeni dondurulmuş kaynağın tam CPU testleri de `VALIDATION.json` içindeki sınırlı kapatma kaydına bağlıdır. Bu sonuç yalnız sınanan profil tercihi hatasının kapanmasıdır; bütün ürün özelliklerinin kabulü değildir.

Bu kayıt hazırlanırken iki ayrı çalışma açıktır: DLL ve veri klasörlerinin ayrıldığı `_storage_` yerleşiminde menü/runtime köklerinin eşitlenmesi ve Vulkan FFX sürüm sorgusuna canlı cihaz bağlamının verilmesi. Bu kaynak bu iki düzeltmeyi içermez. Koşullu dosya yolu ayrışması kontrollü CPU probunda gösterilmiştir; belirli bir oyunda veya fiziksel GPU'da hata yaşandığı iddiası değildir.

## Geri yükleme

[Mevcut bağımsız kaynak arşivi](https://chatgpt.com/library?file_id=libfile_fde3_f-a390ee9dfb5481918d547a0b221c639e_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) `Lemmylevni-2.0.0-Tam-Kaynak.zip` SHA-256 `31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab`. Arşivdeki `restore.py --out YENI_KAYNAK_DIZINI` ile bağımsız bundle'dan taban `1005060dda55b2422bcc6be60dca8e52fd9b04e8` geri kurulur. Yeni boş hedef kullanın. Ardından bu klasörde:

```bash
python3 -B replay-checkpoint.py \
  --repo YENI_KAYNAK_DIZINI \
  --checkpoint source-checkpoint.json \
  --sha256 0a817974b819b0f52dc4aa6df2f7a95298f8dab61290c297baec3561736aa09e \
  --commit a7629f2a347b798b859a03c217f78bda9efd4131 \
  --tree 8021f906974c045d8b7d34d722fb89efdadc2c16 \
  --record YENI_GERI_KURMA_RAPORU.json
```

Beş yama özgün Git commit zincirini geri kurar. `REPLAY-RESULT.json` ve `REPLAY-SOURCE-IDENTITY.json` sonucu, her takipli dosyayı ve aynı kaynak özetini doğrular. Bu klasörü barındıran GitHub commit'i üretim kaynak kimliğinden ayrı kaydedilir.

## Doğrulama kapsamı

`VALIDATION.json` bu revizyonda yürütülen 11 CPU iş akışı adımını, 79 kurucu fonksiyon vakasını, altı temiz çapraz derlemeyi ve 82 gerçek PowerShell komutunun çalıştırıldığı kurulum matrisini bağlar. Matrisin 34 kaydında 30 uygulanabilir vaka geçti, dört vaka uygulanamaz olarak kaydedildi. Tam CPU koşusunun host bölümünde 111 vaka geçti. Model ve çıkarıcı/dönüştürücü sınırlarında denetimli girdiler kullanıldı. `prior-native/` altındaki 13 Windows/WARP vakası önceki `59b2160` kaynak revizyonunda yürütüldü. İlgili beş üretim dosyasının baytları bu kaynakla eşleşiyor.

Doğal tam ürün başlangıcı, gerçek vendor host ve ağırlıklar, Windows/oyun/GPU yürütümü, görüntülenen üretilmiş kare, kalite ve performans ayrı kabul koşullarıdır. Bu devam kaydı ürün arşivi, model ağırlığı ve özel host içermez. Kararlı sürüm kabulü verilmemiştir.
