# İlk açılma • Geri taşınmış katkı geçersizken üçüncü artış

[İkili işaretçilerin](GATE.md) gösterdiği boşluk için dört hesap. Bu seri önceki çıktıya bakmıyor. Geçmiş geçerliyse Settle’ın eski ölçümü kullanabileceği pay korunuyor. Yeni yüzey payı ayrı hesaplanıyor. O anki iki gösterim artışı A ve B, giriş X ve yenilenen faz F. Önceki deneydeki eğrilik C = min(A² / max(X, 6/255), |A| / 2). A yenilendiğinde eksik katkı farkı V = A + C − B. B yenilendiğinde işareti ters.

1. Joint, önceki faz katsayısı K ile K·V'yi doğrudan ekler.
2. Radial, bu farkı yenilenen artışın renk doğrultusuna izdüşürür. Paydada tek kodun karesi sıfıra bölmeyi önler.
3. Collar, her kanalın değişimini o kanalda yenilenen katkının büyüklüğüyle sınırlar.
4. Rebuild, eksik katkıyı V ile yerinde tahmin eder ve üçüncü artışın doğrusal olmayan hesabını yeniden yapar. Saklanmış geçmişe yazmaz.

Hiçbirinin açılma terimi eski katkıdan değişim ölçmüyor. Açılma işareti bir olduğunda ilgili bellek okuması atlanabiliyor. Genel aydınlatma boşluğu bir olduğunda özgün ışık yolu korunuyor. Şimdiki iki artış, bunlardan önce çalışan ortak yüzey tahmininin hatalarını taşıyabilir. Aynı karedeki iki artışın birbirini izleyen aynı işlemin sonucu olması kesin değil. Yanlış faz tahmini sert dokuda yeni renk kaymasına neden olabilir.

Adaylar ölçümlerden önce belirlenmiştir. Durağan görüntüde aynı yanıt, geçersiz geçmişte eski RGB’den bağımsızlık ve tam ışık boşluğunda aynı yanıt sınanacak. Simülasyonda yaş bilgisi sağlanmayan örnekler bu yeni terimi sınamaz. Gerçek gölgelendirici akışı için iki Vulkan vekilinde tüm arşiv denetimleri geçerli. Tek bir gerileme elenmek için yeterli.

## Sonuç

Tüm yeni yöntemler elendi. Düz koyu duvarda dalgalanma sekiz koşulun sekizinde hem Settle’ı hem V3’ü aştı. Bu sonuç aynı yüzeydeki artışları doğrudan eğrilik düzeltmesiyle birbirine dönüştürme varsayımına karşı kanıt.

| Yöntem | Düz iz | Düz dalgalanma | Koyu dokuda dalgalanma | Renkli duvarda dalgalanma | Matematik komutu |
|---|---:|---:|---:|---:|---:|
| V3 | 0,09646 | 0,07458 | 0,64926 | 0,43249 | 10.754 |
| Shield | 0,10645 | 0,10023 | 0,63797 | 0,47808 | 10.884 |
| Settle | 0,13528 | 0,13137 | 0,70580 | 0,49638 | 10.832 |
| Joint | 0,27761 | 0,49058 | 1,29080 | 0,95358 | 10.835 |
| Radial | 0,16495 | 0,21230 | 0,99266 | 0,68532 | 10.840 |
| Collar | 0,27757 | 0,49020 | 1,25701 | 0,94736 | 10.837 |
| Rebuild | 0,28837 | 0,45397 | 1,22830 | 0,89966 | 10.889 |

[İki vekil ve dört hız](evidence/all_motion.json). Okuma, yazma ve bariyer sayıları dört adayda da 674, 131 ve 15. Derleyici sayımı FPS veya kare süresini ölçmüyor. [İşlemci ve gölgelendirici uyumunda](evidence/parity_opening.json) iki geçmiş koşulu ayrı ayrı sınandı. Ham fark en çok 0,00005150 kod. Geçmiş geçerliyken 5.351.904 kanalda 16, kapalıyken aynı sayıda kanalda 16 FP16 → RGB8 eşitsizliği var. Sıfır farklılık sağlanmadı. Geçmiş kapalıyken önceki faz ölçümünden bağımsızlık yalnız X, P, Q sabitken geçerli. Tam akışta P ve Q geçmişten etkilenebilir.

CPU çizgilerinde ve 48 açılmada `directional.step` yaşa sıfır, güvene bir verir. Bu durumda dört adayın sonucu Settle ile aynıdır. İlk görülen yüzey davranışı için bu kayıtlardan iyileşme sonucu çıkarılamaz. [Yeni Vulkan sınavında](DIAGONAL.md) duruş ve yön değişiminde de kayıplar görüldü.
