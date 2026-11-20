# Lemmylevni 2.0 Optimized alias devam kaydı

Tam üretim kaynağı `7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c`, tree `4b461b7fdaf33e1ca570855036d7604fad0df491`, 8560 takipli dosya. Kanonik kaynak manifesti SHA-256 `ff9e8a3ddae5e61ce6efbdabb2767ddabdd0363f93e7387027fd8d9e7c90919b`. Bu klasör özel geliştirme devamı için kaynak ve kanıt tutar.

## Değişiklik

`CC_SILVER_AARDWOLD_OPTIMIZED` ve `OPTIMIZED` adları kurucuda ve çalışma zamanında Classic ailesini seçer. Çalışma zamanı bu adlardan örtük optimizasyon tercihini çıkarır. Geçerli bir açık `Optimized` ayarı önceliklidir.

Menü host model bayraklarını yalnız kullanıcının açık Network seçimi başarıyla kaydedildiğinde günceller. Sonuç karşılaştırması güncel Network baytlarını korur ve eski bir Network haritası algılandığında host/LUT değişikliklerini durdurur. Normal adlandırılmış profil şeması ve yazımı korunur.

**Açık hata:** Normal profil kaydet/yükle/geri al zinciri, yalnız model adından çıkarılan `Optimized` tercihini kaybediyor. `known-open/profile-optimized/` altındaki gerçek üretim yöntemlerine bağlı prob bu kaynakta derleme çıkışı 0 ve regresyon çıkışı 17 ile hatayı yeniden üretti; düzeltme sonrası beklenen çıkış 0. Bu hata düzeltilmedi ve kararlı sürüm kabulünü engelliyor. Geçen mevcut kapılar, bu açık hatanın kapandığı anlamına gelmez.

## Geri yükleme

[Mevcut bağımsız kaynak arşivi](https://chatgpt.com/library?file_id=libfile_fde3_f-a390ee9dfb5481918d547a0b221c639e_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) `Lemmylevni-2.0.0-Tam-Kaynak.zip` SHA-256 `31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab`. Arşivdeki `restore.py --out YENI_KAYNAK_DIZINI` ile bağımsız bundle'dan taban `1005060dda55b2422bcc6be60dca8e52fd9b04e8` geri kurulur. Yeni boş hedef kullanın. Ardından bu klasörde:

```bash
python3 -B replay-checkpoint.py \
  --repo YENI_KAYNAK_DIZINI \
  --checkpoint source-checkpoint.json \
  --sha256 ebcacdeea947bc095170f9b6536770bb7e6fc25e1d9e1c1c2667986396906fea \
  --commit 7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c \
  --tree 4b461b7fdaf33e1ca570855036d7604fad0df491 \
  --record YENI_GERI_KURMA_RAPORU.json
```

Dört yama, özgün Git commit zincirini geri kurar. `REPLAY-RESULT.json` ve `REPLAY-SOURCE-IDENTITY.json` sonucu, her takipli dosyayı ve aynı kaynak özetini doğrular. Bu klasörü barındıran GitHub commit'i üretim kaynak kimliğinden ayrı kaydedilir.

## Doğrulama kapsamı

`VALIDATION.json` bu revizyonda yürütülen 11 CPU iş akışı adımını, 79 kurucu fonksiyon vakasını, altı temiz çapraz derlemeyi ve 82 gerçek PowerShell komutunun çalıştırıldığı kurulum matrisini bağlar. Matrisin 34 kaydında 30 uygulanabilir vaka geçti, dört vaka uygulanamaz olarak kaydedildi. Son odaklı C++ koşusunda 66 host vakası geçti. Model ve çıkarıcı/dönüştürücü sınırlarında denetimli girdiler kullanıldı. `prior-native/` altındaki 13 Windows/WARP vakası önceki `59b2160` kaynak revizyonunda yürütüldü. İlgili beş üretim dosyasının baytları bu kaynakla eşleşiyor.

Doğal tam ürün başlangıcı, gerçek vendor host ve ağırlıklar, Windows/oyun/GPU yürütümü, görüntülenen üretilmiş kare, kalite ve performans ayrı kabul koşullarıdır. Bu devam kaydı ürün arşivi, model ağırlığı ve özel host içermez.
