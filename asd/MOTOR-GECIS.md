# İlk kullanım, değişken rota ve büyük kaynaklar

16 Aralık 2026 · Bağımsız motor araştırması · `arastirma/asd`

[Önceki deney](MOTOR-ILK-KULLANIM.md) · [İlk Windows ve Linux koşusu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49782137546) · [Birleşik koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49782989418) · [Deney kayıtları](kanit/49782989418-motor.txt)

## Gerçek kayıt dosyalarında neleri doğruladık?

Üç kamuya açık Unreal Engine projesinden toplam 5.863 işlem hattı durumu (PSO) satırı okuduk. Her dosyanın commit kimliği, boyutu ve SHA-256 özeti [denetim kodunda](engine/cache_audit.py) sabit. Her dosyada dizin konumları ve uzunlukları, girişlerin çakışmaması, ortak kimlik, tür, gövdenin başındaki shader kimliklerinin kümesi ve dizindeki başvurular karşılaştırıldı. Bu üç dosyada uyuşmazlık çıkmadı.

| Kaynak | Kayıt türü | Grafik | Hesaplama | İlk kullanım karesi bilinen | Bağlama sayısı pozitif |
|---|---|---:|---:|---:|---:|
| [ActionRoguelike](https://github.com/tomlooman/ActionRoguelike/blob/d554f7e2ddf4d30869a517ef3079f5dbc81a15d7/CollectedPSOs/++UE5+Release-5.3-CL-28051148-ActionRoguelike_PCD3D_SM6_1637F1CB4A3E19BF019B4C9BD5A821B6.rec.upipelinecache) | SM6, v25, geliştiricinin oynanış kaydı | 154 | 232 | 386 | 386 |
| [Commandos projesi](https://github.com/oGhostHaze/Commandos/blob/8fe398a84e85f6b8baad9e65b72cd3ec0869626d/Saved/Commandos_PCD3D_SM5.upipelinecache) | SM5, v28, Saved dizininden | 4.416 | 419 | 0 | 0 |
| [weirdplace2](https://github.com/ethanfischer/weirdplace2/blob/ef5adebd4e7947551b9db32b9782e0df18c96ad5/Content/PipelineCaches/Windows/weirdplace2_PCD3D_SM6.stable.upipelinecache) | SM6, v29, Content altındaki kararlı kayıt | 233 | 409 | 0 | 606 |

v25 ve v29 için yalnız bu örneklerdeki dizin yapısı ve kimlik alanları desteklendi. v28 dışındaki biçimler normal sıralama yoluna giremiyor. Kalan grafik durumu alanlarının tamamı çözümlenmedi. Üç kamuya açık dosya farklı amaçlarla oluşturulmuş. Son iki örnekte hangi programların ilk karşılaşmada gerektiğini bu alanlardan çıkarmak mümkün olmadı. Bağlama sayısı derleme sayısını göstermez.

### İlk açılışa etkisi

ActionRoguelike'ta 386 kaydın 308'inde (%79,8) ilk kullanım değeri 0. Bunların 102'si grafik ve 206'sı hesaplama. 60 numaralı kare dahil 332 (%86,0), 1.800 dahil 379 kayıt ilk kez kullanılmış. Bu tek kayıttaki 0 numaralı kareyi ekranda görünen ilk kare veya tek bir takılma olarak yorumlamıyoruz. İlk kullanımın büyük kısmı sayaç başlarken gerçekleşmiş. Bu grup için ilk kullanım sonrasına bırakılan bir hazırlık geç kalır.

| Seçilebilen durum | Dosya sırasıyla 60'a kadar gerekli | Bağlama sıklığına göre gerekli | İlk kullanıma göre teorik üst sınır |
|---:|---:|---:|---:|
| 32 | 31 | 32 | 32 |
| 128 | 127 | 127 | 128 |
| 256 | 255 | 255 | 256 |
| 332 | 331 | 283 | 332 |

Bu tablo aynı geçmiş kayıt üzerinde geriye dönük hesaplandı. İkinci bir oynanış tahmini veya derleme süresi ölçümü yok. 332 seçimde en sık bağlananları öne almak 49 erken durumu kaçırdı. Bu dosyada basit dizin sırası yalnız birini kaçırdı. Benzer sıralamayı başka oyunlarda varsaymıyoruz.

[Oyuna ait](https://github.com/tomlooman/ActionRoguelike/blob/d554f7e2ddf4d30869a517ef3079f5dbc81a15d7/CollectedPSOs/ShaderStableInfo-ActionRoguelike-PCD3D_SM6.shk) ve [ortak](https://github.com/tomlooman/ActionRoguelike/blob/d554f7e2ddf4d30869a517ef3079f5dbc81a15d7/CollectedPSOs/ShaderStableInfo-Global-PCD3D_SM6.shk) iki v1 SHK dosyasında yalnız baştaki 20 baytlık kimlik tablolarını okuduk. Tek başına ilk dosyada 49, ikincisinde 301 satırın bütün başvuruları bulunuyor. Birlikte 433 ayrı kimliğin ve 386 satırın tamamını karşıladılar. [Epic'in SHK açıklaması](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/RenderCore/FShaderStableKeyDebugInfoReader) ve [proje geliştiricisinin kayıt yöntemi](https://tomlooman.com/unreal-engine-psocaching/) bu dosyaların ne için üretildiğini açıklıyor. Değişken anahtar tablosu çözümlenmedi. Kimlik eşleşmesi bytecode, kök imzası veya uygun grafik durumu doğrulaması sağlamaz.

Bu üç projeden **oyuna ait hiçbir shader derlenmedi veya çalıştırılmadı**. Gerçek projelerin verisi geçici olarak okundu, depoya eklenmedi. Denetimi tekrarlamak için araştırma dalında `python -I -B asd/engine/cache_audit.py --pinned-public` yalnız kilitli beş dosyayı alıp özetler. Bu denetimin birim testleri ağ bağlantısına ihtiyaç duymaz. Cronos ve RX 9070 XT hâlâ sınanmadı.

## Kayıttan ilk kullanım hazırlığı

[Hazırlayıcı](engine/record.py) ve [yerel D3D12 deneyi](engine/record_warp.cpp) kendi dört SM 6.0 hesaplama programımızı kullanıyor. Kayıttaki sıra, arşivdeki sıra ve programın istenme sırası farklı. Dört farklı program Windows SDK'daki DXC ile üretiliyor. Çıkan ikili verilerden hem güvenilir başvuru hem v2 deney arşivi oluşturuluyor. Bu iki kopya aynı derlemeden geliyor. Önceden tanımlı v28 kayıt, sürüm, kök imzasının kaynak özeti, her programın kimliği ve tüm baytları denetleniyor. Uyuşmayan veri sürücüye gitmiyor.

Doğrudan oluşturma, tam hazırlık, yalnız iki adaya izin verme ve arşivden bir program çıkarma karşılaştırıldı. Eksik program doğrudan uygulamanın güvenilir kopyasından oluşturuldu. Her koşuda 16 ayrı süreçte 64 ilk isteğin çıktısı doğrulandı. 36 hazır kullanım ve 28 doğrudan istek oluştu. Tasarım gereği dört kolun hedefleri farklı. Toplam 36/64, bir oyunun tahmini isabet oranı olarak kullanılamaz. Altı bozuk paket ayrı ayrı reddedildi.

| Dört istek için ortanca süre | Koşu 1 | Koşu 2 |
|---|---:|---:|
| Doğrudan, istek anı | 0,516 ms | 0,762 ms |
| Tam hazırlık, istek anı | <0,001 ms | <0,001 ms |
| Doğrudan, plan ve oluşturma dahil | 0,527 ms | 0,771 ms |
| Tam hazırlık, plan ve oluşturma dahil | 0,733 ms | 1,009 ms |

Her yöntem dört ölçümle temsil ediliyor. Bu kadar kısa istek anındaki süre saat çözünürlüğüne yakın. Toplamlar yalnız seçim, veri paketleme, önceden PSO oluşturma ve istek anını kapsıyor. SDK derlemeleri, programın açılışı, cihaz kurulumu, yerel paket denetimi, sonuç okuma ve doğrulama hariç. Toplam maliyet arttı. Kazanç ancak bu iş kritik zaman aralığının dışına alınır ve aynı iş oyun tarafından tekrarlanmazsa anlamlı olur.

## Değişken geçişler

[Öngörücü](engine/routes.py) doğrulanmış 12 aday içinde son 12 tamamlanmış geçişi tutuyor. Aynı dizinin arka arkaya iki tam tekrarı görülürse sıradaki durumları seçiyor. İki ile altı adımlık döngüleri ve sabit diziyi tanıyabiliyor. Düzen bozulduğunda son üç geçişin ortak öğelerine dönüyor. Talep henüz bilinmeden karar veriliyor. Hazır nesne yoksa uygulama kendi yoluyla oluşturuyor. Bir çakışma veya art arda iki zayıf sonuçtan sonra üç geçiş boyunca hazırlık başlamıyor.

Ayrı bir CPU sınamasında her satır için 128 farklı başlangıç değeri, 9.216 geçiş ve 55.296 istek kullandık. Bu bölümde seçilen her hazırlığın yetiştiği varsayılıyor. Kapsama sayısı ve kullanılmayan hazırlık sayısı veriliyor.

| Yapay rota | Önceki isabet | Yeni isabet | Önceki gereksiz iş | Yeni gereksiz iş |
|---|---:|---:|---:|---:|
| Tekrarlı | 14.894 | 50.410 | 9.134 | 1.269 |
| %15 olasılıkla kesilen | 14.105 | 19.991 | 9.821 | 5.376 |
| Birbirinden bağımsız seçimler | 11.454 | 6.483 | 11.263 | 6.404 |

Rastgele rotada isabet de gereksiz iş de düşüyor. Boşa giden işin azalması tek başına hız kazancı göstermiyor. Gerçek oyunda bir sonraki bölgenin tanımlarıyla ilişkilendirilemeyen bir geçiş geçmişinden doğrudan PSO oluşturulamaz.

### Ayrı süreçlerde ölçülen süre

İki Windows koşusunun her birinde dört yöntem × yedi senaryo × 12 geçiş, toplam 336 yeni WARP süreci var. Her sürecin altı isteği farklı. Kayıtlar her yöntem ve senaryo için ayrı tutuldu. Zaman ölçümünün başına karar süresini ve grubun tek seferlik kayıt okuma maliyetini, sonuna geçmiş güncellemesini ekledik. Tek bir sürecin oluşturulması, cihaz kurulumu, kaynak programı derleme, gönderim sonrası temizleme ve çıktı okuma bu aralığın dışında. Gerçek ekran sunumu yapılmadı.

| Yöntem | 504 istekte hazır | Kullanılmayan iş | 1. koşu toplamı | 2. koşu toplamı |
|---|---:|---:|---:|---:|
| İstekte oluşturma | 0 | 0 | 329,496 ms | 481,706 ms |
| İlk altı aday | 270 | 192 | 284,768 ms | 422,603 ms |
| Önceki iki geçişin ortakları | 198 | 81 | 300,689 ms | 441,059 ms |
| Döngü ve ortak öğeler | 288 | 69 | 291,802 ms | 424,641 ms |

Önceki yönteme göre hazır karşılama %39,3'ten %57,1'e çıktı. Dönüşümlü iki rotada 6/72 yerine 54/72, üç rotada 6/72 yerine 42/72 karşılandı. İki rotada önceki yöntemin 45,957 ve 68,611 ms toplamlarına karşılık yeni yöntem 42,818 ve 59,728 ms sürdü. Sabit listenin 40,955 ve 61,378 ms toplamlarına göre sonuç iki koşuda ters yönde. Yedi senaryonun toplamında sabit liste %0,5–2,5 kadar daha hızlı kaldı. Hangi durumların hazır olduğu da önemli.

## Arka plan işlemci yükü

[İşçi](engine/worker.h) tek bir görevi alır ve boşta semaforda bekler. Talep anında işçiyi bekleyen bir döngü yok. Önceki işin bitmesi, gönderim sonrasında kontrol edilir. İşçiyi aynı süreç içinde tekrar kullanma ve her bölge için yeni iş parçacığı açma aynı grafik çıktılarıyla karşılaştırıldı. Her bölge için farklı programlar ölçümden önce üretildi. Cihazlar bir deney kolundan diğerine taşınmadı.

Tam isabetli karşılaştırmada altı sıralama × 16 geçiş başına iş parçacığı açılışı 96'dan 6'ya indi. İki Windows çalışmasında yeni işçi açmaya kıyasla işçi çevrimleri %4,5 ve %3,7, sürecin tamamının çevrimleri %1,8 ve %1,9 azaldı. Tamamlanma süreleri yaklaşık %0,2 uzadı. Bu yöntem kendi başına belirgin hızlanma sağlamadı.

[Birleşik deney](engine/worker_warp.cpp) farklı geçişleri aynı cihazda sınadı. 64 deneyde 1.024 geçiş ve 6.144 ilk istek doğrulandı. Her kol 1.536 isteği kapsıyor. Süre geçişteki hazırlık kararı, yükleme, D3D12 durum oluşturma ve komut gönderimi toplamı. Süreç çevrimleri bu kez işçinin kapanışı, geri okuma ve doğrulama dahil ayrı bir aralıkta sayıldı. Önceki ayrı süreç tablosundaki çevrimlerle doğrudan kıyaslanamaz. Bu test tek işçiyle uzun bir yükleme süresi olduğunu varsayıyor. Fiziksel işlemci doygunluğu otomatik algılanmıyor.

| İkinci koşunun birleşik testi | Hazır | Boşa iş | İşçi çevrimi (milyon) | Süreç çevrimi (milyon) | Gönderime kadar |
|---|---:|---:|---:|---:|---:|
| Doğrudan | 0 | 0 | 0 | 4.575 | 1.242,9 ms |
| Sabit liste, her seferinde yeni işçi | 732 | 732 | 663 | 4.925 | 1.053,7 ms |
| Sabit liste, aynı işçi | 732 | 732 | 624 | 4.802 | 1.040,2 ms |
| Döngü ve ortak öğeler, aynı işçi | 792 | 228 | 435 | 4.684 | 1.080,0 ms |

Son iki satır karşılaştırıldığında kullanılmayan iş %68,9, arka plan çevrimleri %30,3 ve süreç çevrimleri %2,5 azaldı. Gönderime kadar süre %3,8 uzadı. Doğrudan oluşturmaya karşı süre %13,1 kısaldı ve süreç çevrimleri %2,4 arttı. Süreç çevrimleri CPU doluluğunu yüzde olarak göstermez. Hazırlık ve talep çakışması görülmedi. Çakışma ve geç sonuç ayrıca zorlanarak CPU testinde incelendi.

## Son testteki alternatif ve bağımsız geçişler

[Son Windows deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49783590447) 160 deneme, 2.560 geçiş ve 15.360 isteği kapsıyor. Dört yöntemin sırası dengelendi. Yeni alternatif iki tekrar gördüğünde döngüye göre seçim yapıyor. Tekrar bulamadığında doğrulanmış ilk altı adaya dönüyor. Zayıf isabet ve gecikme halinde üç geçiş atlama kuralı aynı. Sabit, ortak öğe ve yeni alternatifin hepsi aynı kalıcı işçiyi kullanıyor.

**Yeni rota testi** önceki dört diziden bağımsız. Üç ailede sekizer farklı başlangıç değeriyle 24 yeni rota üretildi. Her birinde 16 geçiş ve geçiş başına dört grafik, iki hesaplama isteği var. Düzenli dizilerde dönem 2–6 geçiş arasında. Kesintili dizide ilk dönemden sonra her adımda yaklaşık %20 olasılıkla yeni grup seçiliyor. Son ailede seçimler birbirinden bağımsız. İşçi gerçek istekleri seçim sırasında görmüyor. Aynı 24 dizi her yöntemde tekrarlandı. Her satırın paydası 2.304 istek.

| Yöntem | Hazır | Boşa iş | Gönderime kadar | Okuma ve kapanış dahil | Süreç çevrimi, doğrudana göre |
|---|---:|---:|---:|---:|---:|
| İstekte oluşturma | 0 | 0 | 1.516,3 ms | 2.219,1 ms | referans |
| Sabit liste | 1.097 (%47,6) | 1.033 | 1.293,2 ms | 2.028,6 ms | +%5,7 |
| Döngü, aksi halde ortak öğeler | 882 (%38,3) | 324 | 1.361,4 ms | 2.083,1 ms | +%2,7 |
| Döngü, aksi halde başlangıç listesi | 1.342 (%58,2) | 812 | 1.272,2 ms | 2.000,4 ms | +%4,2 |

Yeni alternatif, sabit listeye göre hazırlık isabetini 245 artırdı, boşa giden işi %21,4 azalttı. Gönderim süresinde sabit listeye karşı %1,6 ve ön hazırlık olmayınca ölçülen süreye karşı %16,1 avantaj vardı. Aynı sırayla karşılaştırıldığında süreç çevrimleri %1,5 azaldı ve %4,2 arttı. Sabit listeye karşı avantaj küçük ve bu üçüncü karşılaştırmanın yalnız bir Windows koşusu var.

- Yeni düzenli rotalarda 768 isteğin 334'ü yerine 517'si hazırdı. Kesintili rotalarda 427 yerine 490, rastgele rotalarda 336 yerine 335 isabet görüldü. Rastgele seçimlerde öngörü üstünlüğü yok.
- Önceden bilinen iki rota sırayla geldiğinde 384 istekten 192 yerine 336'sı hazırdı. Yeni rotalardaki kazanıma bu sayılar eklenmedi.
- Dört önceden bilinen dizi de dahil edilirse yöntem başına 3.840 istekte sabit liste 1.829, yeni alternatif 2.398 isabet sağladı. Araştırma kararı için yukarıdaki ayrı rotaları esas alıyoruz.
- Günlüklerdeki 160 satır, rota üretimi ve seçim geçmişi bağımsız hesaplanarak yeniden kontrol edildi. Başlatılan görev, hazır istek ve boşa giden hazırlık sayılarında fark yoktu. Üç Windows çalışmasında da ayrı süreç deneyinin 336 gözleminde aday maskesi, gerçekleşen çağrılar, görüntü kapsamı ve zaman toplamları ayrıca kontrol edildi.

Üçüncü koşu ilk iki koşunun denetimlerini de tekrarladı. Tam hazırlıkta dört programın istek anı yine 0,001 ms altında, plan ve oluşturma dahil toplamı 0,891 ms, doğrudan yol 0,641 ms çıktı. İlk iki koşudaki maliyet yönü değişmedi.

## Büyük ve değişken bellek yükü

[Deney](engine/large_warp.cpp) geçici ham tamponları 28 grup, 4 ayrı dağılım ve grup başına 8–40 iş ile sınadı. Grup başına veri miktarı yaklaşık 0,14–16 MiB arasında değişti. Her yöntemde 2.817 işin 752.037.376 baytını (717,2 MiB) okuyup doğruladık. Grup özetleri dört yöntem arasında aynı. Bu miktar test boyunca işlenen veri. Eşzamanlı VRAM kullanımıyla karıştırılmamalı.

| Yöntem | Oluşturma | En yüksek canlı alan | İş yükü düştüğünde ölçülen alan | Birikimli tahsis |
|---|---:|---:|---:|---:|
| Her çıktı için ayrı tampon | 2.817 | 33,875 MiB | 4,188 MiB | 831,06 MiB |
| Grup başına tek tampon | 112 | 31,688 MiB | 0,750 MiB | 721,00 MiB |
| Yalnız boyutu aynıysa tekrar kullan | 108 | 31,688 MiB | 14,500 MiB | 693,00 MiB |
| Boyut sınıfları, sınır ve küçültme | 88 | 32,000 MiB | 0,750 MiB | 426,75 MiB |

İş yükü düştüğünde sütunu dört senaryoda da aynı konumda (sıfırdan sayılan 13. grup) alınan ölçümlerin en yükseğini gösteriyor. [Yeni yerleşim](engine/large.h) kapasiteyi küçük basamaklarla yukarı yuvarlıyor. Gereksinim önceki ve güncel grubun toplamına göre yarıdan fazla azaldığında yalnız boşta olan kaynaklar bırakılıyor. İki ayrı yapay baskı noktası da denendi. [Tamamlanma kontrolü](engine/buffer_flight.h) doğrudan komut ve kopya işlemlerini aynı kaynak için izliyor. Kaynak ediniminde ek bekleme yok. Okuma ve doğrulama için kuyruğun tamamlanması bekleniyor.

Yeni yöntem ayrı tamponlara göre %96,9 daha az tahsis yaptı. Aynı boyutlu tamponlarla karşılaştırıldığında tahsis sayısı %18,5, belirtilen düşüş noktasındaki canlı alan %94,8 azaldı. Tepe alanı ise 31,688'den 32 MiB'ye çıktı. İlk küçük deneydeki %50 tepe düşüşünü burada tekrarlamadık. Dört dağılımda da aynı genel yük sırası kullanıldı. 32 MiB ortak geri okuma alanı, sürücü maliyetleri ve oyun dokuları tabloya dahil değil.

Gönderim süreleri dört dağılımda toplandığında grup başına tek tampon 68,7 ve 131,3 ms, boyut sınıflı havuz 94,4 ve 85,0 ms sürdü. Doğrulama dahil tam süreler sırasıyla 450,7 ve 771,3 ms ile 457,3 ve 770,2 ms. İki hızlı adayın sırası değişti. Bu verilerle en az sayıda tahsis yapan yöntemi otomatik olarak en hızlı kabul edemeyiz. Grup başına tek tampon yaklaşımı ortalama canlı alanı da daha düşük tuttu (12,85 MiB karşısında 15,64 MiB). Buradaki ortalama eşit ağırlıklı grup sonu örnekleri üzerinden hesaplanıyor.

## Karar

İlk kullanım zamanı bulunan kayıtlarla başlamak ve mevcut yükleme süresinde seçici hazırlık yapmak araştırmayı sürdürmek için en güçlü aday. Yüksek işlemci baskısında ortak öğelerle sınırlamak daha az iş üretiyor. Rastgele geçişlerde tahmine güvenmemek gerekiyor. Dinamik bir otomatik geçiş henüz sınanmadı.

En önemli eksik, aynı oyun sürümünün program baytlarını, kök imzalarını ve grafik tanımlarını güvenilir bir kaynakla eşleştirmek. Şu an kimlikleri okuyabiliyoruz. Oyunun zaten hazırladığı durumların tekrar oluşturulmasını önlemek, gerçek ilk kullanım zamanlarını ve fiziksel GPU üzerindeki kare süresi değişimini ölçmek gerekiyor. Bunlar doğrulanmadan dağıtım veya otomatik oyun profili önerilmiyor.

## Doğrulama ve kapsam

[İlk kaynaklar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d9cdb71e594be6d7d252bd1baada86b1482c9179) · [Kayıt ve birleşik denetim](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/608d78dc45c66316201e330682008f8ee8c82e8b) · [Yeni geçişlerle karşılaştırma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/6c329c6ad78a85b204962b6c8432cf633688bb67) · [İş akışı](../.github/workflows/asd-engine.yml)

Son iki koşunun her birinde Linux ve Windows'ta 56 Python testi geçti. Linux ASan ve UBSan testleri 10.000 işçi görevini, 120.000 geçişi, 64 farklı büyük tampon dağılımını ve önceki testleri kapsadı. WARP koşularında oluşturma sırası değiştirildi. Kuyruk işi, bekleme süresi ve doğrulama yükü yöntemler arasında mümkün olduğunca eş tutuldu. Sayaçların kapsamı yukarıda her deney için ayrı belirtildi. Windows ölçümleri GitHub Actions makinelerinde yapıldı. Alınan sonuçlar belirli bir oyunun takılma yüzdesi, GPU süresi, FPS değeri ya da fiziksel VRAM tüketimi olarak kullanılamaz.

Değişiklikler yalnız araştırma dizini ve onun iş akışında. Ürün koduna, yükleyiciye, oyun dosyalarına, gecikmeye, VSync'e, kuyruk ayarlarına ve kare çarpanına dokunulmadı. Sürüm veya oyun test paketi çıkarılmadı.
