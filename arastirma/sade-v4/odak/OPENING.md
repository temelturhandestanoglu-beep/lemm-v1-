# İlk açılma • Geri taşınmış katkı geçersizken üçüncü artış

[İkili işaretçilerin](GATE.md) gösterdiği boşluk için dört hesap. Bu seri önceki çıktıya bakmıyor. Geçmiş geçerliyse Settle’ın eski ölçümü kullanabileceği pay korunuyor. Yeni yüzey payı ayrı hesaplanıyor. O anki iki gösterim artışı A ve B, giriş X ve yenilenen faz F. Önceki deneydeki eğrilik C = min(A² / max(X, 6/255), |A| / 2). A yenilendiğinde eksik katkı farkı V = A + C − B. B yenilendiğinde işareti ters.

1. Joint, önceki faz katsayısı K ile K·V'yi doğrudan ekler.
2. Radial, bu farkı yenilenen artışın renk doğrultusuna izdüşürür. Paydada tek kodun karesi sıfıra bölmeyi önler.
3. Collar, her kanalın değişimini o kanalda yenilenen katkının büyüklüğüyle sınırlar.
4. Rebuild, eksik katkıyı V ile yerinde tahmin eder ve üçüncü artışın doğrusal olmayan hesabını yeniden yapar. Saklanmış geçmişe yazmaz.

Hiçbirinin açılma terimi eski katkıdan değişim ölçmüyor. Açılma işareti bir olduğunda ilgili bellek okuması atlanabiliyor. Genel aydınlatma boşluğu bir olduğunda özgün ışık yolu korunuyor. Şimdiki iki artış, bunlardan önce çalışan ortak yüzey tahmininin hatalarını taşıyabilir. Aynı karedeki iki artışın birbirini izleyen aynı işlemin sonucu olması kesin değil. Yanlış faz tahmini sert dokuda yeni renk kaymasına neden olabilir.

Adaylar ölçümlerden önce belirlenmiştir. Durağan görüntüde aynı yanıt, geçersiz geçmişte eski RGB’den bağımsızlık ve tam ışık boşluğunda aynı yanıt sınanacak. Simülasyonda yaş bilgisi sağlanmayan örnekler bu yeni terimi sınamaz. Gerçek gölgelendirici akışı için iki Vulkan vekilinde tüm arşiv denetimleri geçerli. Tek bir gerileme elenmek için yeterli.
