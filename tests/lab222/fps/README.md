# #503 için fiziksel ölçüm

Bu dizinde fiziksel koşu sonucu yoktur. `empty.json` boş kayıt şemasıdır. `reference.json` değişiklik öncesi kaynakları sabitler. `measure.py` Python 3.9+ standart kitaplığını kullanır. Windows kayıt adımı ayrıca PresentMon 2.3.1 gerektirir. Bu dosyalar ürünle yüklenmez.

## Hazırlık

Her hücreyi kendi klasöründe ölçün. İlk hedef Cronos, RX 9070 XT, Silver Optimized, Sade 2,00 ve 2560×1440. Önce FG kapalı, sonra XeFG 2×, ardından 3840×2160 deneyin. CPU ve GPU sınırındaki sahneleri, farklı NR noktalarını ve farklı rotaları ayırın. Gerçek derinliği olmayan CoD2 gibi bir koşu yalnız olumsuz kontroldür. FPS limiti farkı maskeliyorsa limitin kaldırıldığı ayrı bir test profiliyle tekrarlayın. Asıl profilin sınırını ve gecikmesini değiştirmeyin.

`empty.json` dosyasını `cell.json` olarak kopyalayın. `candidate_sha` alanına ürünün 40 haneli SHA’sını, `context` alanlarına makine ve sahne kimliklerini yazın. `hardware` ve `real_depth` yalnız doğrulanmışsa true, `nr_path` SR veya Present, `model` Silver Optimized, `sade` 2, `fg` off veya XeFG 2x, `cpu_or_gpu_bound` CPU veya GPU, `vsync` true veya false, `fps_limit` sayısal olmalı. Sınırsız için 0 kullanın. İki filtre A’ya sabitlenmiş profilin SHA-256 değerini `run` yazdırır. Model dosyası için PowerShell’de `(Get-FileHash -Algorithm SHA256 .\model.onnx).Hash.ToLower()` kullanılabilir.

Aşağıdaki örnekler bu dizinde Windows komut istemi içindir. Bir hücrede eşlenmiş tur sayısı en az beştir. Birbirini izleyen turlarda sıra ters çevrilir. Her iki turdan sonra başlangıç noktası kayar. Karar sınıra yakınsa tur ekleyin.

```bat
python -X utf8 -IB measure.py plan cell.json --pairs 5 > runs.json
python -X utf8 -IB measure.py run "D:\Test\OptiScaler.ini" B "D:\Test\Game.exe"
```

`old` her zaman `d0cff78`, `new` adaydır. İlgili sürümü ayrı test kurulumunda çalıştırın. A iki filtre kapalı, B yalnız #503, C yalnız Boiling 0,20, D her ikisi açık. A2, A’nın tekrarıdır. `plain` ek GPU/CPU profil kaydı kapalı kontroldür. PresentMon her koşuda aynı şekilde açık kalır. Yalnız ayrı bir laboratuvar uygulaması varsa `plan --experiment` ile E karşılaştırmasını ekleyin. E ürün INI’sinde seçilemez. WARP çıktısı bu şemaya fiziksel koşu olarak girilemez.

`run` yalnız [DlssNr] içindeki iki filtre anahtarını geçici değiştirir. Oyun kapanınca veya komut hata verince özgün dosyayı bayt düzeyinde geri yükler. Oyun sırasında kaydedilen başka ayarlar da bu test kopyasından silinir. İstemci hemen kapanıyorsa oyun komutunu yazmayın, oyunu elle başlatıp kapattıktan sonra Enter’a basın. Kesinti sonrası oyun kapalıyken `python -IB measure.py restore "D:\Test\OptiScaler.ini"` kullanın. Mevcut `.fps222.bak` ile yeni koşu başlamaz.

## Kayıt ve analiz

İlk geçerli model ve kararlı geçmişi doğrulayın. Aynı kayıt noktasında aynı gürültü tohumu, kamera rotası ve başlangıç geçmişiyle ikinci komut isteminde kayda başlayın. PID ve dosya adlarını her koşuya göre değiştirin. `capture` üç saniye bekler, 90 saniye kaydeder ve QPC frekansını yazdırır.

```bat
python -X utf8 -IB measure.py capture PresentMon-2.3.1-x64.exe 4120 newB-1.csv
python -X utf8 -IB measure.py trace newB-1.csv 4120 10000000 "XeFG 2x"
python -X utf8 -IB measure.py log newB-1.log
python -X utf8 -IB measure.py analyze runs.json > report.json
python -IB test_measure.py
```

`runs.json` içindeki her satıra göreli CSV yolunu, gerçek PID ve QPC frekansını girin. Her koşuda kopyalanan bağlamı bağımsız kontrol edin. Silver yerine standart ağa dönen, gücü veya çarpanı değişen koşuyu tekrarlayın. `app_clock_verified` için Application zamanlarını bağımsız gerçek kare kaynağıyla karşılaştırın. Sunucu veya ara katman etiketlerini doğrulamadan gerçek kare kabul etmeyin. `image_verified` aynı ayardaki eski ve yeni piksel, alfa ve geçmiş karşılaştırmasını gerektirir. XeLL veya SDK onayı tek başına `latency_verified` kanıtı değildir.

- `trace` tek PID ve zincirde ilk ve son Application QPC damgaları arasındaki gerçek aralıkları hesaplar. Intel XeSS-FG ek karelerini ve görüntülenmiş satırları ayrıca sayar. Sunum sayısı fiziksel ekran hızı anlamına gelmez. 89–91 saniye dışı, tekrarlı, kimliği belirsiz veya saati geri giden kayıtlar reddedilir. En yavaş %1 FPS, yukarı yuvarlanan en uzun %1 aralığın ortalamasının tersidir. P95 ve P99 üst sıradaki değerlerdir.
- Yalnız etkin #503 dönemi için aynı sahneye kırpılmış günlükten `log` alın. `counters` alanına SR veya Present içeren nesneyi yazın. Kapalı koşuda null kalır. İlk ve son gözlem arasındaki fark kullanılır. Seyrek kayıt ölçümün tamamını kapsamayabilir. Kapanıp açılma veya süreç değişimi sonrası dönemleri birleştirmeyin. Eski sürümde sıfırlama nedenleri bulunmaz.
- `telemetry` alanlarını bağımsız kaynaktan ölçün. CPU ilk kurulum ve tahsis sürelerini sıcak kayıt ortalamasından ayırın. GPU aralıklarını aynı kuyruğun zaman damgalarından, bitmiş komutlardan alın. `warm_filter_gpu_ms` iki filtrenin toplamı, `warm_503_gpu_ms` yalnız bağımsız #503, `warm_nr_gpu_ms` tüm zincirdir. #503 kapalıyken veya birleşikken ayrı zamanı null bırakın. Tepe bellek ölçümünü nominal doku boyutu yerine gerçek karttan alın. Ağ çağrısını, tamamlanan #503 işini ve değişen piksel sayısını kendi kanıtlarından sayın. Kaydedilen komutun tamamlandığını varsaymayın. Bulunmayan ölçümü null bırakın. Geri okumayla normal koşuyu bozmayın.
- `analyze` her koşuyu ve eşlenmiş farkları yazar. Pozitif kayıp gerilemeyi gösterir. Birim tek kare değil eşlenmiş turdur. Tek yönlü %95 Student üst sınırı gerçek FPS’de %1, en yavaş %1 ve P99’da %2’yi aşmamalıdır. E−D için ayrıca yeni A/A ortalama mutlak gürültüsüyle karşılaştırma yapılır. Görüntü, gecikme, tekrar eden duraklama, model, kapsama ve ölçüm yükü denetimleri bağımsızdır. Eksik veya olumsuz kanıt varsa kabul çıkmaz. Geçersiz dosya çıkış kodu 1, engelli rapor 2, o hücrenin sınırlar içinde olması 0 verir. Tek hücre tüm sahneler için kanıt sayılmaz.
