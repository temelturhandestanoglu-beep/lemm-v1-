# C1 — mevcut CPU fixture bağlarının güncellenmesi

Düzeltilmiş C1'in kabul edilmiş üretim kodu değişmeden, bu kodun parçalarını alan beş eski fixture yeni Config/Context alanları ve inline Measure header ile eşlendi. Eksik önsözü zaten sabit budget=0 ile temsil eden fixture'larda capNrOnly=false; üretimden zaten alınan classifyBudget ifadesi kopyalanmadı. Üretim kabul algoritması ve mevcut beklentiler değiştirilmedi.

RED: beş entrypoint eksik isimler yüzünden derlenemedi. Son GREEN: guide_safety50/50; history_reuse24/24; native_guides36/36; fsr_admission76/76 kontrol; legacy_fsr19/19. Legacy fixture'ın ilk uyum denemesinde eklenen alan aggregate sıra hatasına yol açtı; yalnız Stage& alanının sonrasına taşındı, ilk başarısız kayıt korundu.

Bu uyum çalışması C1 davranış kabulünün yeniden tasarlanması değildir. Üretim PresentExperimental.h, bu koşular boyunca c67826189226e1ae2fea0f1ff6ad90181f73319d ile aynıydı. Tüm53kanonik grup D aşamasında son kaynakla yeniden çalışacaktır.
