# Oyun simülasyonunun bütünleşik incelemesi

İncelenen özel kaynak/test dalı `simulation/game-loop-20261121`. Taban `0682aaf702b94386e37fbe94720b37cd69c7f7ad`, uç `dc62920a5bff8eb5d5e53869b7fcd6869f4c7ed6`. Paketlenmiş diff'in değişiklik bölümü aynı Git aralığının çıktısıyla bayt düzeyinde eşleşti (SHA-256 `5acf20e8232dcacbe0f841097867e73d19d7da7488303182d9d07f0076242b76`). Değişiklikler 37 belge ve test dosyasında. Üretim dosyası değişikliği yok.

## Bulgular

**Kritik.** Bulgu yok.

**Önemli — P2.** DXGI ve wrapper çağrı süreleri kendi olay aralıklarından uzun olsa da bağımsız doğrulayıcı bunları kabul edebiliyor. `tests/game_simulation/native/verify.py:124` içindeki Present denetimi iki süreyi birbirine göre denetliyor. `tests/game_simulation/native/verify.py:177` içindeki grup denetimi yalnız seri wrapper sürelerinin toplamını grubun tamamına sığdırıyor. Oysa gerçek sürücü görüntü ve varsa yakalama kaydını wrapper çağrısından önce oluşturuyor (`tests/game_simulation/native/driver.cpp:500`, `:507`), dönüşü aynı saatle ölçüp ardından Present kaydını yazıyor (`driver.cpp:350`). `tests/game_simulation/report/build.py:75` bu ayrı çağrı sürelerinden raporun yüzdeliklerini ve maksimumunu hesaplıyor.

R2'nin bağımsız doğrulamadan geçen gerçek `early.jsonl` izinde B zincirinin ikinci görüntüsü ve ona ait Present dönüşü aynı 420 ms zaman diliminde. Grubun sonu 420381 µs. Dolayısıyla bu wrapper için mümkün olan en uzun süre 381 µs. Sıfır tabanlı 12. olayda yalnız `wrapperUs=227` değerini 20000'e ve `nativeUs=226` değerini 19999'a çevirdim. Kopyayı her JSON nesnesi için `json.dumps(row,separators=(',',':'))+'\n'` ile yazdım ve SHA-256 özetini yeniden hesapladım (`f586ddc77aab1ab4d04bcc11cd31d50a8a9dfbfcb2d1cb4c7a0857e5f2fe964a`). `Oracle('early',read_trace(copy,sha256),original_smoke_dir,original_pid).run()` değişmiş izin tamamını kabul etti. Gerçek grup işi 29548 µs olduğu için toplam denetimi geçebiliyor.

Düzeltme, her kare çağrısının birbirini izleyen gözlemlere sığdığını da doğrulamalı. Çağrının en erken başlangıcı için grup başlangıcı, önceki görüntü/yakalama kaydının milisaniye alt sınırı ve önceki seri çağrının hesaplanmış en erken bitişi kullanılır. En erken başlangıç + wrapper süresi, Present kaydının milisaniye üst sınırını veya kesin grup bitişini aşmamalı. Yeni denetim tutulmuş kayıtlara çevrimdışı uygulanabilir. Eski koşunun frozen yükü ve hosted makbuzu korunmalı, yenilenen doğrulayıcının hash'i ayrı kaydedilmeli. Ölçümü yapan sürücüde bu bulguya bağlı bir yanlışlık saptanmadı.

**Küçük.** Ayrıca düzeltme gerektiren bulgu yok.

## Doğrulanan kanıt ve kapsam

- R3 dondurulmuş yükündeki 15 tam üretim dosyası ve beş aralığın gerçek Git nesnelerine göre baytlarını karşılaştırdım. Native generator dahil 19 test girdi hash'i aynı dal ucuyla eşleşti.
- R1 sağlıklı çocuk 2173 ile durdu. Son kalıcı sağlıklı kayıtta iki grup ve beş görüntü vardı. Sonlandıran çağrı ve nedeni bilinmiyor.
- R2 sağlıklı çocuk 2173 ile durdu. D3D12 debug iletisi 921, GPU işi sürerken bir kaynağın son referansının bırakıldığını kaydetti. Sağlıklı akışın iki resize, 2×–6×, 25 görüntü ve 10 yakalama içeren ön bölümü korunmuş. A'nın kapanış kaydı yok. Uzun çalışma atlandı. R2'nin hangi Release çağrısında sona erdiği bilinmiyor.
- `native/driver.cpp:538` kendi kuyruğuna Present'ten sonra ayrı fence koyuyor ve ilk bırakma işleminden önce tamamlanmasını bekliyor. `native/driver.cpp:331` beklemeyi 10 saniye ile sınırlıyor. İki zincir farklı DIRECT kuyruklarına sahip. R3 öncesi kapsam incelemesinde dokuz oracle testi, yedi çapraz derleme ve iki PE bağlantısının kayıtları mevcut.
- CPU koşusundaki 31 üretim dosyasının hash'lerini Git'teki içerikle karşılaştırdım. Entegre seed 21 ham izinin 162 olayı, 17.065.000 sanal µs, sanitizer çıkışı 0 ve SHA-256 özeti `e0c5679b38d37ac51dd95800c31d4f2c22c9e158401eb97ca2dc6c253b586ba2` sonuç makbuzuyla eşleşti. 34 aralık, seed 21 tekrarı, seed 22 sıra değişimi ve 500 ms mutasyonundaki davranışsal RED önceki bağımsız incelemede kaydedilmişti. LeakSanitizer kapalı.
- Rapor üreticisi yeni özel HTML raporunu oluşturmak için iki profilin makbuzlarını ve dondurulmuş kaynağı eşleştiriyor. R1 ve R2 retleri korunmuş. 6 aktarım testi ve rapor üreticisinin önceki 6 odaklı regresyonu bağımsız görev incelemelerinde kayıtlı. Geniş eski test paketi bu incelemede tekrar çalıştırılmadı.

## Karar kapsamı

Özel kaynak/test checkpoint'i, tarihlenmiş ölçüm ve hata kayıtlarıyla saklanmaya uygun. P2, çağrı sürelerinin bağımsız doğrulama iddiasını etkiliyor. R3'te ancak tam uzun oturum kaydı geldikten sonra görülen DXGI arşivleme sınırı aşağıda ayrı belirtildi. Yeni doğrulama makbuzu hazırlanırken yakalamalar, ayrı kaynak ve sentetik kareler, kabul edilen DXGI Present sayıları ve CPU sanal süreleri kendi kanıtlarıyla kullanılabilir.

İnceleme fiziksel ekran gözlemi, RX 9070 XT performansı, gerçek oyun/Streamline, özel Daniel host veya model çıktısı, ürün ZIP'i/release ve Pazar'a kadar kesintisiz çalışma hakkında kabul vermiyor. Notion, zamanlayıcı ve uzaktaki kalıcı checkpoint kanıtları ayrı yürütme adımları. Tarayıcıdaki etkileşim ve mobil yerleşim bu incelemede gözlenmedi.

## R3

Windows çalışması `44855582967`, iş `136696879053`, hosting `fa13bd844514fdb43e6a4f6bd80723ad7127a54f`. Windows işi ve dört çocuk süreci başarıyla tamamlandı. İş günlüğü SHA-256 `67b8185ad3570f25cf994725bfae4e005f70b2dd997900c76b7260d0e13549de`. Geri kazanılmış 37 dosyanın her birini aktarım makbuzuna karşı yeniden özetledim. Toplam 23.814.331 bayt eşleşti. Smoke ve soak için CI'da bağımsız doğrulama başarıyla tamamlandı.

| Çocuk | Tamamlanan grup | Görüntüye ait Present | Bağımsız çağrı süresi ihlali |
| --- | ---: | ---: | ---: |
| Early | 1 | 2 | 0 |
| Injected | 2 | 4 | 0 |
| Game | 8 | 29 | 0 |
| Soak | 4.205 | 16.820 | 0 |

Her izde her tamamlanmış grup için yukarıdaki seri en-erken-bitiş hesabını bağımsız olarak uyguladım. Toplam 16.855 görüntü sunumunun tümü sığıyor. Zaman sınırına en yakın çağrıda 14 µs pay vardı. Bu sonuç, P2'nin tutulmuş R3 yüzdeliklerine zarar verdiğine ilişkin kanıt olmadığını gösteriyor. Kod genel kullanımda hatalı veriyi hâlâ kabul edebiliyor.

A zincirinin kapanışını B zincirinde 4× grup ve B'nin kapanışı izledi. Küçültülmüş pencerenin gerçek Present1 sonucu S_OK. Smoke doğrulayıcı dört yeniden özetlenmiş bozulmayı reddetti. Uzun oturumda ilk ve son tamamlanmış grup arasında **300.054.716 µs** geçti. En büyük iki grup arası boş süre 75.174 µs, toplam fazla boş süre 1.036.945 µs ve bütçe 15.002.735 µs.

**Uzun oturumda debug kapsamı.** D3D12 canlı hata callback kaydı başarılı (HRESULT 0). Soak sonunda hem D3D12 hem DXGI kuyruklarında tam 1.024 tutulan ileti bildirildi ve kontrol edilen hata sayısı 0. DXGI stderr'indeki 1.024 iletinin tümü performans uyarısı 820. D3D12 canlı callback ayrı koruma sağlıyor. `tests/game_simulation/native/driver.cpp:145` ve `:171` DXGI tarafında yalnız depolanmış kayıtları okuyor. Oturumun tamamına ait atılmış ileti sayısı kaydedilmemiş. R3 için “canlı D3D12 ve tutulan DXGI iletilerinde hata görülmedi” denebilir. Bütün DXGI iletilerinin kayıpsız denetlendiği iddiası doğrulanamıyor. Eksiksiz hata izlemesi gerekiyorsa sonraki hedefli koşuda yalnız hata ve bozulma önem düzeylerini geçiren bir DXGI depolama filtresi ve kuyruk kayıp sayısı kaydedilebilir. Kare veya zaman ölçümleri bu sınıra bağlı değil. [Microsoft Learn, DXGI ileti sınırı](https://learn.microsoft.com/en-us/windows/win32/api/dxgidebug/nf-dxgidebug-idxgiinfoqueue-getmessagecountlimit) · [Microsoft Learn, düşürülen ileti sayısı](https://learn.microsoft.com/en-us/windows/win32/api/dxgidebug/nf-dxgidebug-idxgiinfoqueue-getnummessagesdiscardedbymessagecountlimit)

## P2 düzeltmesinin kapsamlı olmayan son denetimi

`423e4da` değişikliğindeki dört test ve rapor dosyasını inceledim. Üretim ve Windows sürücüsüne dokunulmadı. `native/verify.py` her çağrının en erken seri bitişini görüntü/yakalama satırından itibaren yürütüyor ve hem o Present'in milisaniye diliminin sonuyla hem grubun kesin bitişiyle sınırlıyor. `report/build.py` önce CI'da kullanılan frozen makbuzu kendi doğrulayıcısıyla eşleştiriyor. Sonra güncel doğrulayıcıyla smoke ve soak izlerini yeniden okuyup her iz ve doğrulayıcı için SHA-256 saklıyor. İstatistikler aynı denetlenen satırlardan üretiliyor.

Tam olarak aynı `f586ddc7…` bozuk R2 kontrolünü tekrar koştum. Eski sürüm kabul etti. Yeni sürüm en erken 440000 µs, mümkün olan son 420381 µs gerekçesiyle reddetti. Yeni sınır regresyonlarını da içeren bağımsız test sonucu 11/11. Gerçek R3 ve gerçek CPU izinden yeni, geçici rapor ürettim. Beş görüntü çifti ve 16.855 sunum geçerli. İlk/son grup farkı 300054,716 ms. Frozen doğrulayıcı `178d50ac1067c0062b6126e68815eb3c880fb3ae8a34779bc25e6c0aea95769c` ve çevrimdışı denetim `d36bba0146fa7f208b39f1378eac1dd0bc9f0f013206b77e7a78decce2359092` olarak ayrı saklandı ve yerelde doğrulandı. İncelenen HTML tüm DXGI iletilerinin kayıpsız denetlendiği iddiasında bulunmuyor.

**Son karar.** P2 kapandı. İncelenen düzeltme ve tutulan gerçek sonuçlar özel kaynak/test checkpoint'i için uygun. Yeni kritik veya önemli bulgu yok. Yukarıdaki 1.024 kayıtlık DXGI sınırı R3 için korunacak kapsam açıklaması. Ürün ve fiziksel donanım kabulü açık.

Ardından `a1a1772` içindeki iki belge değişikliği incelendi. HTML raporunun görünür kapsam bölümüne ve README'ye DXGI denetiminin saklanan iletilere dayandığı ve silinen ileti sayısının ölçülmediği eklendi. Bu ifade R3 kanıtıyla uyumlu.
