# Lemmylevni 2.3.8 NR-Dahil bağımsız teslim denetimi

**Sonuç: geçti.** `Lemmylevni-2.3.8-NR-Dahil.zip` 517.519.297 bayt. SHA-256 `da5cd70e1fb049e04da53197907b759ca3a44232ebc45d9bb4d2ed8e86a1c4b2`. Kaynak commit `db4365a4acaaeae8f4da425e7565c6e4b5c79420`.

| Denetim | Doğrulanan sonuç |
|---|---|
| ZIP ile mühürlenmiş ürün ağacı | 1.957 üye, 859.579.204 açılmış bayt. Her üyenin CRC'si ve SHA-256 özeti akışta denetlendi. Tüm dosyalar paket ağacındaki karşılıklarıyla eşleşti. |
| Ürün envanteri | `0e6544c84d06330818b2df3e53725d70d315973e58ff52f3bf0e8b9f296a92f1` |
| Kaynak ve derleme | 9.015 izlenen dosya Git nesneleriyle eşleşti. Yedi PE'nin boyutu, özeti ve mimarisi, dört shader'ın core DLL'deki tekil bayt konumu, 39/39 CPU iş akışı, betik ve günlükleri doğrulandı. |
| Kurucu matrisi | 34 kayıt, 30 uygulanabilir ve eski sürümle baytları eş dört uygulanamaz durum. 82 gerçek PowerShell komutu ve günlük SHA-256 değeri doğrulandı. 22 komut beklenen ret yolunu sınadı. |
| Yaşam döngüsü | x64'te dokuz, x86'da beş PowerShell komutu geçti. Her mimaride dört ek ayar/yeniden deneme aşaması doğrulandı. |
| Son paketle bütünleşik KUR ve ACO | 12 PowerShell komutu ve 47 kontrol, model koruma ve iki mimaride hata sonrası geri alma dahil. ACO'nun 28 kontrollü testi son ürün envanteriyle eşleşti. |

Windows'a hedeflenen ikililer çapraz derlendi. Kurulum testlerinde Linux PowerShell ve gerçek dosyalar kullanıldı. Windows kayıt defteri, resmî kurucunun/hostun çalışması, fiziksel GPU, oyunda sunulan kareler ve gecikme bu kabulün dışında kaldı. Makine tarafından okunabilir ayrıntılar `final-archive-review.json` dosyasındadır.
