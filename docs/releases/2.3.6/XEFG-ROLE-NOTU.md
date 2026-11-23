# XeFG ve AntiLag2 kare türü

XeFG'nin normal sunum yolunda üretilmiş ara kareler, oyunun özgün karesinden önce gelir. AntiLag2'ye tür bildiren mevcut yol, her gruptaki ilk kareyi özgün, aynı kimliği taşıyan sonraki kareleri üretilmiş sayıyor. Bu yüzden normal bir grubun ilk ve son karelerini ters işaretliyor. 2.3.6'da bu uyumsuzluk açık kaldı. İncelenen oyun kaydı ANR'ye ait. XeFG'deki bu hatanın fiziksel FPS etkisi ölçülmedi.

## Yeniden üretim

Ürün kaynaklarından derlenen test, grup kimliğini dış sunum kancasında yakalıyor, SDK sayısını ilgili gruba aktarıyor ve AntiLag2'ye giden bildirimi okuyor. Normal çıktı sırası, sürümde incelenen Intel DLL'sinin sunum döngüsünden alındı. DLL'nin SHA-256 değeri `ec5e0c65e075570c6ede72618bb666d0be0c2e10b2ea9762c0fe8cb8e375ab27`. Yalnız-üretilmiş kontrolü, SDK'nın `XEFG_SWAPCHAIN_DEBUG_FEATURE_SHOW_ONLY_INTERPOLATION` sözleşmesini kullanır. Bu deneyde DLL veya ekran kartı çalıştırılmadı.

| Çıktı dizisi | SDK sayısının geliş zamanı | AntiLag2 bildirimi |
|---|---|---|
| Üretilmiş, üretilmiş, özgün | İlk çıktıdan önce veya son çıktıdan sonra | Özgün, üretilmiş, üretilmiş |
| Üretilmiş, özgün | İlk çıktıdan önce | Özgün, üretilmiş |
| Özgün | İlk çıktıdan önce veya son çıktıdan sonra | Özgün |
| Üretilmiş, yalnız-üretilmiş modunda | İlk çıktıdan önce | Özgün |

Grup kimliği ve çıktı sayısını denetleyen varsayılan testte 25 senaryo geçti. Ayrı kare türü deneyinde altı senaryonun dördü uyumsuzluğu yeniden üretti. Bu deney hata tespit ettiğinde sıfırdan farklı çıkış kodu verir.

```sh
python tests/test_xefg_batch_status.py --out /tmp/xefg-grup
python tests/test_xefg_batch_status.py --probe-producer-roles --out /tmp/xefg-kare-turu
```

## Düzeltme sınırı

SDK, dış sunumdan sonra kuyruğa gönderilen toplam kare sayısını, interpolasyon sonucunu ve üretimin etkin olup olmadığını bildirir. İçteki tek bir native `Present1` çağrısının türü bu alanlarda yoktur. Aynı grup kimliği özgün ve üretilmiş karelerde kullanılır. Normal döngü iki tür için de aynı DXGI sunum parametrelerini taşır. SDK sonucu geç gelirse ilk çağrı anında çok kareli bir grubun ilk ara karesiyle tek özgün kare aynı görünür. Bu yüzden sırayı her durumda tersine çevirmek yanlış bildirimleri başka karelere taşır.

İncelenen XeFG DLL'sinin PresentMon olayı, aynı iş parçacığında native sunumdan önce gerçek kare türünü taşır. Olay verisinde swapchain kimliği yoktur. Düzeltme için bu olayın ilgili native swapchain, üretici ömrü ve tek sunum girişimiyle eşleşmesini doğrulamak gerekir. AntiLag2 geçmişini context ömrüne bağlayan düzeltme, mekanizma yeniden başlatıldığında eski kimliği temizler. Bir grubun içindeki kareler aynı kimliği paylaşmaya devam eder.
