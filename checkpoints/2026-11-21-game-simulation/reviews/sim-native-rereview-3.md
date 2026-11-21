# Windows WARP R2, son aday incelemesi

**Karar:** P1 ve P2 giderildi. Bu iki bulgu açısından R2 Windows koşusunun başlatılmasına engel kalmadı.

İncelenen fark `8a36d780ef7df5cff3062b641a3e07bd7a8d912c..54a4a8e1104c2ee62b738705973342d793316ae2`. Değişiklik yalnızca `tests/game_simulation/native/driver.cpp` içinde.

- **P1, kapanışta ciddi hata.** Başarılı akışta bütün Chain nesneleri ve sahip oldukları grafik kaynakları `RunCase` dönüşünde yok oluyor. `Run` bu dönüşten sonra `CheckDebug` çağırıyor (590–591). Debug kuyruğu tarandıktan sonra kayıtlı callback’in kaldırılması HRESULT ile denetleniyor, son atomik ciddi hata sayacı alınıyor ve sonucun sıfır olması gerekiyor (188–194). Kayıt kaldırılamazsa koşu başarısız. İstisna yolunda kayıtlı callback için önceki yıkıcı temizliği korunuyor. Device kapsamı sona erdikten sonra ve `end` satırı yazılmadan önce atomik sayaç bir kez daha denetleniyor (610–613).
- **P2, wrapper süresi.** İki saat okuması `Stage` lambdasında doğrudan `PresentImpl/Present1Impl` çağrısının başına ve sonuna yerleştirilmiş (355–361). Giriş ve çıkıştaki stderr yazımıyla flush ölçüm dışında. Sanal saatli denetimin ham kaydı, önceki kodda 1.837/1.853 µs, son adayda 37/53 µs ve her iki sürümde aynı dönüş değerlerini gösteriyor.

Uygulayıcının kayıtlarında dokuz oracle testi başarılı, yedi Windows hedefli derleme ve iki PE bağlantısı sıfır çıkışlı. Bu incelemede testler yeniden çalıştırılmadı. R2'nin gerçek Windows sonucu bekleniyor. R1'de sağlıklı süreç için kaydedilen 2173 çıkışının nedeni bilinmiyor.
