# 2.1.17 · Direct3D 12 kaynakları ve işlem hattı süreleri

Bu çalışma iki soruyu ayırır. Hangi çağrılar uzun sürdü? Bunlar hangi kaynak kare aralıklarıyla aynı zamana denk geldi? Eşzamanlılık tek başına nedenselliği göstermez. Oyun kendi iş parçacığında başka bir işi bekliyor olabilir. 2.1.16'nın dört oyun günlüğünde bu ölçümler bulunmadığından geriye dönük bir PSO veya bellek tahsis süresi çıkarmıyoruz.

## 1. Bellek kaynağı çağrıları

Geliştirici ölçümü varsayılan olarak kapalı. Oyun süreci başlangıcında `LEMMY_217_TRACE=1` ile etkinleştirilir. [Mevcut D3D12 yolları](../../OptiScaler/hooks/D3D12_Hooks.cpp) kurulmuşsa `CreateCommittedResource` ve `CreatePlacedResource` çağrılarının CPU tarafından görülen süresini QPC ile ölçer. Kancaların kurulum koşulları korunur. Intel uzantısına erken dönen işlemler ve daha yeni API çeşitleri kapsam dışında kalır.

[Ölçüm kodu](../../OptiScaler/dlssnr/Creation217.h) altı sabit sayaç grubu kullanır. Çağıranın dönüş adresi yalnız bellekte sınıflandırılır. `exe` ana yürütülebilir dosyayı, `mod` OptiScaler'ı, `other` motor DLL'leri dahil diğer veya tanınmayan çağıranları kapsar. Kaynağın nihai sahibi bu bilgiden kesinleşmez. Ölçüm sırasında adres, kaynak içeriği, shader baytları ve dosya yolu kaydedilmez.

- Kaynak oluşturma yoluna dosya yazma, GPU beklemesi ve yeni GPU işlemi eklenmedi. Sayaç meşgulse örnek atlanır. `dropped_total` kümülatiftir.
- Kare gözlemcisi çalıştıkça yaklaşık beş saniyede bir her dolu grubun toplam çağrısı, başarısız çağrıları, 2 ms'yi aşanları, toplam QPC süresi ve en uzun tek çağrının sınırları `LemmyCreate217` olarak yazılır. İş parçacıkları üst üste çalışabileceğinden bu süreleri toplayarak takılma süresi hesaplanmaz.
- Son eksik pencere kapanışta zorla yazılmaz. Sıfır örnek, ölçülen bir sıfır maliyet anlamına gelmez. Tek oturum için `python -B tools/creation217.py --opti OptiScaler.log` yeterlidir.

## 2. PSO ve durum nesnesi olayları

[TraceCreation217.cpp](../../tools/TraceCreation217.cpp) geliştiriciye yönelik çevrimdışı ETL okuyucusudur. Oyun içine ek kitaplık yüklemez. [Microsoft'un olay tanımlarında](https://github.com/microsoft/DirectX-Headers/blob/656fef2c2310bf41060741887713670718917655/include/directx/D3D12Events.h) 155–156 PSO oluşturmayı, 157–158 durum nesnesi oluşturmayı ve 159–160 durum nesnesine eklemeyi çevreler. Bunlar API süreleridir. Sürücünün yalnız shader derlemesine ayırdığı zamanı ayrıca vermez. 63–64 nesnenin doğum ve ölümünü belirtir. Bu iki olay süre hesabına alınmaz. 72 ve 91 yalnız yığın ve kaynak oluşturma anlarıdır. ETW verisi seçili oyun sürecinin tüm modüllerini kapsar.

Ölçüm için Windows SDK ve Visual Studio geliştirici komut istemi kullanılabilir. Komutlar kaynak ağacının kökünden çalıştırılır. Geçici dosya adı olarak önceden kullanılmamış adlar seçin. ETW oturumunu yalnız kayıt süresince ve yeterli izinlerle başlatın. [Logman](https://learn.microsoft.com/windows-server/administration/windows-commands/logman-create-trace) bu sağlayıcının diğer süreçlerden gelen olaylarını da kaydedebilir. Ham ETL ve ara metni yerel tutun.

```bat
cl /nologo /W4 /EHsc /std:c++20 /O2 /utf-8 tools\TraceCreation217.cpp /Fe:"%TEMP%\TraceCreation217.exe"
"%TEMP%\TraceCreation217.exe" --self-test
logman create trace LemmyDx217 -p "{5D8087DD-3A9B-4F56-90DF-49196CDC4F11}" 0x484 5 -ct perf -o "%TEMP%\LemmyDx217.etl" -ets
```

Hedef bölüm geçilince kendi başlattığınız kaydı durdurun. Örnekteki 1234 yerine aynı oturumdaki `LemmyHitch217` veya `LemmyCreate217` satırının işlem numarası kullanılır. Aynı bilgisayar, aynı açılış ve aynı oyun oturumu gerekir. Yeniden kullanılan işlem numaraları tek başına farklı oturumları ayırt edemez.

```bat
logman stop LemmyDx217 -ets
"%TEMP%\TraceCreation217.exe" "%TEMP%\LemmyDx217.etl" 1234 > "%TEMP%\D3D12-217.txt"
python -B tools/creation217.py --opti OptiScaler.log --etw "%TEMP%\D3D12-217.txt"
```

[Çözümleyici](../../tools/creation217.py) işlem numarası ve QPC frekansını karşılaştırır. Birden çok oturum reddedilir. Kayıp içeren, yarım kalan veya doğrulanamayan ETW girdisinden süre üretilmez. Süreler aynı işlem, görev, iş parçacığı ve etkinlik kimliğindeki başlangıç ve bitişlerden hesaplanır. Belirsiz iç içe çiftler, tek kalan uçlar ve ters zamanlı ölçümler `etw_unmatched` sayacına girer. Sağlayıcının ilgili olayları gerçekten sunması işletim sistemi ve çalışma zamanına bağlıdır. `etw_status` alanı ile `pso_pairs` birlikte değerlendirilmelidir.

## 3. Karar ve sınama

`LemmyHitch217` için kalibrasyon hatası 100 µs'yi geçiyorsa eşleştirme yapılmaz. Diğerlerinde aralık her iki yandan hata ve bir mikrosaniye kadar daraltılır. `overlap` alanında yalnız bu aralığa denk gelen olayların sayıları yer alır. Kaynak sayaçlarında her grubun yalnız en uzun çağrısı eşleştirilebilir. Aynı iş birden fazla seride gözükebilir. `correlated_hitches` benzersiz ekran donması sayısı değildir.

Aynı rota ilk ve tekrar geçişte, aynı çözünürlük ve sürücüyle denenmeli. Önce `exe`, `mod` ve `other` ayrılmalı. Tekrarlanan görüntü duraklamasıyla birlikte görülen uzun çağrılar sonraki araştırmanın adayıdır. Sürücüye ait önbellek paylaşımı, oyunun kaynaklarını değiştirme, çizim atlama, geçici shader kullanımı ve ASD bu deneye dahil edilmedi.

[CPU testi](../../tests/lemmylevni2/creation217.py) 2.1.16'da eksik sayaç nedeniyle kırmızıydı. Yeni başlıkla sekiz yazıcı ve bir okuyucu altında bir milyon örneğin tümü sayıldı veya atlama sayacına girdi. ASan ve UBSan ile sınandı. Yerel ortamda LeakSanitizer kullanılamadı. Sentetik ETW çiftleri, bozuk iz, saat uyuşmazlığı ve mahremiyet sınırları ayrıca sınandı. Windows `--self-test` sağlayıcı filtresini denetler ve WARP üzerinde 32'şer gerçek committed ve placed kaynak ile hesaplama PSO'su oluşturur. Bu test ETW sağlayıcısının gerçek oyundaki olay kapsamını veya Radeon performansını ölçmez.
