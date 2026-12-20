# NR çağrı aralığı ve XeFG eşleştirmesi

[Ölçüm kodu](../../OptiScaler/dlssnr/FrameEvents213.h) aynı iş parçacığında henüz gönderilmemiş XeFG girdisine denk gelen NR çağrısını o girdiye bağlar. Önceki sürüm bu çağrıyı kendi NR serisinden çıkarıyordu. Örneğin 27,5 ms aralıklı üç NR çağrısından ortadaki XeFG ile eşleşirse bitişik iki aralık, raporda tek bir 55 ms aralık gibi görünüyordu.

Yeni `LemmyFrame213` özetlerindeki `nr_calls=all` işareti, ilgili yoldaki kaydedilebilen tüm dış çağrıların eşleşmeden bağımsız sayıldığını belirtir. Bu başlangıçlar, `LemmyHitch217` olaylarına da temel olur. Aynı çağrı iki seride görünebilir. Sayılar toplanmaz.

- `NR-SR-call`, `NR-present-call` ve `NR-dispatch-call` kendi başlangıçlarını ölçer. Bu serilerde `joined`, aralığın sonundaki NR çağrısının açık bir XeFG girdisine bağlandığını gösterir. Bağlantı, sağlayıcının sonradan o girdiyi gönderdiğini garanti etmez.
- `XeFG-input` için `joined`, CPU süresi ve gönderim ofseti kaydedilmiş kaynak girdisi anlamını korur. Aynı girdiye bağlı çağrılarda CPU ve GPU için ayrı ayrı en yüksek süre saklanır. Ofsetler yalnız sağlayıcı zaman çizelgesinde yer alır.
- Her dış çağrı kendi biletini taşır. Geç GPU ölçümü hem çağrının hem sağlayıcının tam bilet numarası doğrulanarak işlenir. Yuvası yenilenmiş sağlayıcıya süre aktarılmaz. İç içe gözlemciler yeni aralık oluşturmaz.
- `dropped_total`, `lost_events`, 16 yuvalık bekleme ve ayrı pencere başlangıçları dikkate alınır. Bir çağrı, ağın gerçekten çalıştığını veya görüntünün ekranda gösterildiğini kanıtlamaz. Bu ölçümden giriş gecikmesi hesaplanamaz.

## Tekrarlanabilir CPU testi

[Deneyde](../../tests/lemmylevni2/olcum217.py) bilinen 1.069 sabit aralığın her biri 27,5 ms. 81 tekli ve 7 ardışık çift, toplam 95 çağrı XeFG ile eşleştirildi. Bilinen bu dizi, gerçek oyunun kare kayıtlarının yeniden oynatımı değildir.

| Ölçüm | Önceki kaynak 4b70075 | Yeni ölçüm |
|---|---:|---:|
| XeFG aralığı | 1.069 | 1.069 |
| Eşleşen XeFG girdisi | 95 | 95 |
| NR aralığı | 974 | 1.069 |
| 50 ms üstü NR aralığı | 88 | 0 |

Önceki kaynakta aynı senaryonun ilk doğrulaması başarısız oldu. Yeni sürüm üç NR yolunda da 70,001 ms uzun aralığı birer kez kaydetti. Tam 50 ms eşik üstü sayılmadı. Aynı girişe ait iki ayrı çağrı, gecikmiş GPU sonucu, sayaç penceresi, yuva yenileme ve çakışan gözlemler sınandı. Oyun günlüğündeki benzer toplamlar tek tek olayların nedenini göstermez.

```sh
python3 -I -B tests/lemmylevni2/olcum217.py
python3 -I -B tests/lemmylevni2/events213.py
python3 -I -B tests/lemmylevni2/hitch217.py
```

Yerel çalıştırmada ASan ve UBSan açıkken kontroller geçti. Bu ortamda LeakSanitizer çalışamadığı için yerel tekrar `ASAN_OPTIONS=detect_leaks=0` ile yapıldı.
