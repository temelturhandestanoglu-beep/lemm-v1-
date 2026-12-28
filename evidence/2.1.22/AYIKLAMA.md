# Uygulama ve paket denetimi

Başlangıç d0cff78. Kaynak taraması tüm izlenen ürün dosyalarını, MSBuild girişlerini, kurucu ve paket araçlarını, INI ve geçiş testlerini kapsar. Eski kullanıcı dosyası üzerinde silme yapılmaz.

| Aday | Okuma, yazma, tüketim | Karar, kontrol ve geri dönüş |
|---|---|---|
| İki OptimizedLayers, LayerMode | Config ve paket eski profili okur ve saklar. Runtime, key.layers ve config.layers alanlarını sıfırlar. ACO rota seçimi modelle sabit. | İki okumada ortak layersWord, güncel açıklama. Katman profillerini geri yüklemek için motor ve ağırlık uyumu gerekir. Int4 model seçimi çalışır. Cascade, eski AntiHalo ve PassEstimate ayrı bayraklar. |
| Dört eski renk ayarı | Config, LemmyMatchMigrated ve Present/SR koruması | Ayarlar görünür. Yeni eşleme açık kullanıcı işlemiyle uygulanır. Önceki değerler otomatik dönüştürülmez. nr_menu218 ve RGB10 regresyonu. |
| Daniel ve Lmxxf | Selector yalnız Mochizuki ve Off sunuyor. MSBuild girdisi yok. | Eski motorları geri eklemedik. Eksik AMD kurulumuna onarım bilgisi. Ayrı NVIDIA yolu korundu. run.py proje kontrolü. |
| ManualInputPolling | Şablon ve INSTALL-DLSSNR önerisi dışında tüm kaynak ve paket adımlarında okuyucu, yazıcı, menü ve tüketici yok. | Eski öneri ve boş anahtar şablondan çıkarıldı. Mevcut INI silinmez. Eski uygulamaya dönülürse eski şablon kullanılabilir. |
| AmdRtgi ve AmdLook | Config okur, saklar. SettingsFromConfig 16 + 21 değer taşıyordu. Bunlardan appearance sabit. Host tüketmiyor. Bağımsız RtgiNative türü duruyor. | Aktarım kaldırıldı. cleanup222 gerçek kesitte 37 okumadan 1'e, 164 bayttan 16'ya geçişi ve etkin alanları denetler. Bağımsız motor tekrar bağlanırsa aktarım o aşamada geri alınmalı. |
| CrashSnap.cpp | Tüm yapılandırmalarda aynı koşulsuz ClCompile girdisi. EnableCrashSnap hiçbir yapılandırmada çağrılmıyor ve dışa aktarılmıyor. | Yalnız proje girdisi çıkarıldı. Kod geçmişi, Fault222, aygıt kaybı ve ACO kurtarma duruyor. Geri dönüş tek proje girdisi. |
| Paket | Eski 1.531 yol ve iki farklı konumdaki dokuz x86 bağımlılığı | Kaldırılan yollar geri gelmedi. Dokuz bağımlılık açılış ve onarım sırası gereği yerinde. inventory222, tam kurulum ve açılış sınamaları. |
