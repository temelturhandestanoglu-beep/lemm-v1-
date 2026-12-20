# NR çağrı aralığı ve XeFG eşleştirmesi

[Ölçüm kodu](../../OptiScaler/dlssnr/FrameEvents213.h) XeFG ile eşleşen NR çağrılarını da NR serisinde tutar. Böylece 27,5 ms aralıklı üç çağrıdan ortadaki XeFG ile eşleştiğinde bitişik aralıklar tek bir 55 ms aralık olarak görünmez.

## Numaralı Streamline girişleri

DX12'de DLSSG girdisi ile XeFG çıktısı kullanılırken [Streamline çağrıları](../../OptiScaler/hooks/Streamline_Hooks.cpp) sağlayıcıyı, bağlam neslini, oyun kare numarasını ve görünüm kimliğini geçici olarak işaretler. Bu bilgilerle DLSS veya RR değerlendirmesinde başlayan NR çağrısı başka iş parçacığında başlayan XeFG girdisine bağlanabilir. XeFG'nin kendi sayacı oyunun kare numarasından farklı olabilir.

- Her iki geliş sırası da desteklenir. Önce NR geldiyse tamamlanan CPU ve GPU ölçümleri sonradan eşleşen bilete de işlenir. Sonraki GPU sonuçları için özgün çağrı bileti korunur.
- Bağlam yeniden oluşturulursa, sağlayıcı değişirse veya sayaç geri dönerse eski eşleşme alanı kapatılır. Eksik görünüm kimliği, geçersiz kare numarası, gönderimi tamamlanmış sağlayıcı girdisi veya geri dönüştürülmüş bilet için eşleşme üretilmez. 250 ms sınırı yalnız eski kayıtları eler.
- Açık bir kimlik bildirilen yolda aynı iş parçacığındaki son bilete dönülmez. Kimlik sağlamayan diğer girişlerde mevcut iş parçacığı kuralı sürer. İzleyici sürücüye ek iş göndermez ve eşleşme beklemez.
- `sl_tagged` geçerli kimlik taşıyan aralıkları, `sl_matched` bunların kesin bağlananlarını, `sl_unmatched` bağlanamayanlarını sayar. Bir sağlayıcı girdisine birden çok NR çağrısı bağlanabilir. Bu nedenle iki seride toplamların aynı olması gerekmez. `LemmyHitch217` içindeki `sl_join` ve `prev_sl_join` iki tarafta ortak sağlayıcı biletini, sıfır ise kesin bağ bulunmadığını gösterir. Ekrana sunulan kareler bu kayıtlardan sayılamaz.

Yeni `LemmyFrame213` özetlerindeki `nr_calls=all` işareti, ilgili yoldaki kaydedilebilen tüm dış çağrıların eşleşmeden bağımsız sayıldığını belirtir. Bu başlangıçlar, `LemmyHitch217` olaylarına da temel olur. Aynı çağrı iki seride görünebilir. Sayılar toplanmaz.

- `NR-SR-call`, `NR-present-call` ve `NR-dispatch-call` kendi başlangıçlarını ölçer. Bu serilerde `joined`, aralığın sonundaki NR çağrısının bir XeFG girdisine bağlandığını gösterir. Bağlantı, sağlayıcının sonradan o girdiyi gönderdiğini garanti etmez.
- `XeFG-input` için `joined`, CPU süresi ve gönderim ofseti kaydedilmiş kaynak girdisi anlamını korur. Aynı girdiye bağlı çağrılarda CPU ve GPU için ayrı ayrı en yüksek süre saklanır. Ofsetler yalnız sağlayıcı zaman çizelgesinde yer alır.
- Her dış çağrı kendi biletini taşır. Geç GPU ölçümü hem çağrının hem sağlayıcının tam bilet numarası doğrulanarak işlenir. Yuvası yenilenmiş sağlayıcıya süre aktarılmaz. İç içe gözlemciler yeni aralık oluşturmaz.
- `dropped_total`, `lost_events`, 16 yuvalık bekleme ve ayrı pencere başlangıçları dikkate alınır. Bir çağrı, ağın gerçekten çalıştığını veya görüntünün ekranda gösterildiğini kanıtlamaz. Bu ölçümden giriş gecikmesi hesaplanamaz.

## GPU süresinin işe bağlanması

`LEMMY_217_TRACE=1` ile açılmış oturumlarda [iş sayacı](../../OptiScaler/dlssnr/backend/mochizuki_runtime/JobTimes217.h) ağ değiştirilirken veya oturum kapanırken `LemmyJob217` özeti verir. Normal tek geçiş, gerçek iki geçiş, Hızlı 2 ve vektörsüz tahmin ayrı tutulur. Yöntem değişimi, geçmiş sıfırlaması ve iki yuvalı ilk hazırlık `reset-or-change` grubuna girer. Frame Reuse ve bölünmüş komutlar kapsam dışıdır.

Mevcut dört yuvalı Vulkan sayacı, N numaralı zamanlı kayıttan sonra N−3 numaralı kaydın sonucunu okuyabilir. Önceki işin teslimi kayıt başlamadan tamamlanmışsa ve bütün çağrılar için yeni, geçerli ölçümler geldiyse iş ortalamaya girer. Başlangıç ve kapanıştaki eksik işler nedeniyle `complete` sayısı `submitted` sayısından küçük olabilir. `complete=0` ölçüm bulunmadığını gösterir. Var olan teslim göstergesi beklenmeden okunur. Tanılama kapalıyken bu ek okuma yapılmaz.

`record_mean_ms` bir `record_all` çağrısının ortalama GPU ölçümüdür. `record_sum_per_job_ms` aynı işin çağrı süreleri toplamının ortalamasıdır. D3D12 kopyalarını, çağrılar arasındaki aşamaları ve sunumu içermez. Bu toplamdan ekrandaki kare süresi hesaplanamaz.

## Tekrarlanabilir CPU testi

[Deneyde](../../tests/lemmylevni2/olcum217.py) bilinen 1.069 sabit aralığın her biri 27,5 ms. 81 tekli ve 7 ardışık çift, toplam 95 çağrı XeFG ile eşleştirildi. Bilinen bu dizi, gerçek oyunun kare kayıtlarının yeniden oynatımı değildir.

| Ölçüm | Önceki kaynak 4b70075 | Yeni ölçüm |
|---|---:|---:|
| XeFG aralığı | 1.069 | 1.069 |
| Eşleşen XeFG girdisi | 95 | 95 |
| NR aralığı | 974 | 1.069 |
| 50 ms üstü NR aralığı | 88 | 0 |

Önceki kaynakta aynı senaryonun ilk doğrulaması başarısız oldu. Yeni sürüm üç NR yolunda da 70,001 ms uzun aralığı birer kez kaydetti. Tam 50 ms eşik üstü sayılmadı. Aynı girişe ait iki ayrı çağrı, gecikmiş GPU sonucu, sayaç penceresi, yuva yenileme ve çakışan gözlemler sınandı.

Ek testte 5.000 aralıkta tüm bilinen kimlikler eşleşti. İki iş parçacığında 50.000 kare ve son kayıtları boşaltan 16 ek kare boyunca geliş sırası her karede ters çevrildi. On uzun aralığın her biri iki seride de aynı sağlayıcı biletiyle kaydedildi. Farklı bağlam, farklı görünüm, sıfır ve atlanmış numara denemeleri ilgisiz biletlere bağlanmadı. Bu deney oyundaki eşleşme oranını ölçmez.

İş sayacının CPU testinde 100.000 adet iki çağrılı işten sorgu halkası içinde tamamlanabilen 99.997 iş ölçüldü. Yapay 7 ms ve 7 ms kayıtları, çağrı başına 7 ms ve iş başına 14 ms verdi. Eksik veya gecikmiş iki çağrıdan yalnızca birinin doğru gelmesi işin ortalamaya girmesi için yeterli olmadı.

```sh
python3 -I -B tests/lemmylevni2/olcum217.py
python3 -I -B tests/lemmylevni2/events213.py
python3 -I -B tests/lemmylevni2/hitch217.py
```

Yerel çalıştırmada ASan ve UBSan açıkken kontroller geçti. Bu ortamda LeakSanitizer çalışamadığı için yerel tekrar `ASAN_OPTIONS=detect_leaks=0` ile yapıldı.
