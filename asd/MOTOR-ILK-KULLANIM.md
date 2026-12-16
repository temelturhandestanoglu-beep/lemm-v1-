# İlk kullanımda DX12 hazırlığı ve değişken bellek yükü

16 Aralık 2026 · Bağımsız motor araştırması

[İlk karşılaştırma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49777607508) · [Yükleme süresine göre seçim](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49778160706) · [Ölçüm kayıtları](kanit/49778160706-motor.txt)

## Deneyin kapsamı

Deney kendi Direct3D 12 uygulamamızda, Windows'un WARP yazılım bağdaştırıcısında çalışıyor. Gerçek bir oyuna, sürücü ayarına, kurucuya veya ürün koduna dokunmadık. Buradaki sonuçlar ilk karşılaşmada bir PSO nesnesini hazırlamanın maliyetiyle ilgili. PSO, shader'ları ve grafik ayarlarını bir arada tanımlayan işlem hattı durumu. HLSL kaynak derlemesi ve cihaz kurulumu zaman aralığının dışında. Fiziksel kartta sürücünün gerçekten kaç program derlediğini bilmiyoruz.

[Önceki denemede](MOTOR-DX12.md) aynı işi tekrarlamak ucuzlamıştı. Bu kez her süreçte altı farklı durum yalnızca birer kez isteniyor. Her ölçüm yeni bir süreç kullanıyor. Sürücü veya işletim sistemi önbellekleri silinmedi. Testler çevrimdışı ve yalnız deney için oluşturulmuş girdilerle çalıştırıldı.

## Kayıtları kullanma

[UE dizin okuyucusu](engine/ue_index.py) v28 kayıtlarının tamamını denetledikten sonra, dışarıdan verilen uygunluk listesinde hem anahtarı hem tam gövdesinin SHA-256 özeti eşleşen tanımları sıralıyor. İlk kullanım bilgisi olmayan, kimliği çelişen, aynı içerikte yinelenen ve ışın izlemeye ait satırlar seçilmiyor. Önce ilk kullanım karesi, eşitlikte bağlama sayısı, sonrasında anahtar kullanılıyor. [Sıralama testi](engine/test_ue_order.py) 10 bin sentetik satırı bağımsız bir hesapla karşılaştırıyor.

[Senaryo](engine/scene.py) yapay bir v28 kaydının sırasını 12 bilinen WARP tarifine aktarıyor. Bir oyunun shader'larını bu kayıttan üretmiyor. Kök imzası ve shader kaynak parçaları, örnek sürümü ve kimliği kontrol ediliyor. Bu 12 tarif ile UE üstverisi arasındaki eşleme deneye özgü. Gerçek Cronos kaydı veya shader arşivleri okunmadı. Bir dosya adının eşleşmesi bu eşlemeyi kurmaz.

## Arka plan hazırlığı neden her seferinde çalışmamalı?

[İlk denetimde](engine/scene_warp.cpp) ana iş parçacığı bir yükseklik haritası ile daha küçük çözünürlüklerini hesaplarken, seçilen PSO'lar arka planda hazırlanıyor. Yapay uyku yok. Yük bittiğinde yeni arka plan işi alınmıyor. [İlk istek](engine/first.h) sonuç hazırsa onu bir kez alıyor. Hazır değilse normal cihaz çağrısını yapıyor. Bir istek arka plandaki işle çakışırsa aynı PSO için iki oluşturma çağrısı olabilir. Çakışmaları ayrıca sayıyoruz. Ana iş parçacığı, arka plan işçilerinin bitmesini ancak komutları gönderdikten sonra bekliyor. Görüntü ve hesaplama sonuçları sonradan okunup beklenen değerlerle karşılaştırılıyor.

İlk çalışmanın 104 sürecinde 13.312 renk pikseli ve 208 hesaplama değeri doğrulandı. Her uzun ve kısa yük senaryosunda beşer ölçümün ortancaları aşağıda. İşe göre sıralanan altı durum düşük öncelikli tek işçiyle hazırlanıyor.

| Önceki kaydın ilk altı seçiminden gerekli olanlar | İstekte oluşturma | Önceden seçme | 30 talepten hazır karşılanan | Beş ölçümde daha hızlı |
|---|---:|---:|---:|---:|
| 6, uzun yük | 5,427 ms | 4,671 ms | 30 | 5 |
| 3, uzun yük | 5,417 ms | 5,184 ms | 15 | 5 |
| 0, uzun yük | 5,424 ms | 5,423 ms | 0 | 2 |
| 6, kısa yük | 3,096 ms | 3,714 ms | 0 | 0 |

Tablodaki toplam, Python tarafında tek seferlik hazırlık ile C++ tarafında işçi başlatmadan komut gönderimine kadarki sürenin toplamı. İşlem başlatma, ölçüm altyapısı, işçi temizliği, GPU tamamlanması ve ekran sunumu hariç. Bu, bir kare süresi, gerçek shader takılma yüzdesi ya da FPS ölçümü değildir. Kısa yükte beş denemenin beşinde de talep ve hazırlık çakıştı. Bu koşulda yaklaşık %20 ek süre oluştu.

12 adayı dört işçiye paylaştırmak doğru rotada 30 talebi karşıladı ve toplam 30 gereksiz hazırlık yaptı. Tek işçiye aynı 12 adayı vermek de 30 talebi karşıladı ve 25 ek işlem yaptı. Tek işçiye yalnız altı erken aday vermek 30 talebi ek işlem olmadan karşıladı. Aynı rota varsayımı bozulduğunda avantaj azalıyor. Örneğin rota tamamen değiştiğinde 12 aday hazırlayan tek işçi 30 talebi karşıladı, altılı seçim hiçbirini karşılayamadı.

## Yükleme süresi ve maliyet sınırı

[İkinci deneyde](engine/window.py) sıralama ve doğrulama bir kez yapılıyor. Bu maliyet her hazırlık grubuna tam olarak bir kez eklendi (557.400 ns). Her rota için yeni bir geçmiş kullanıldı. Daha önce ölçülmüş en az üç örnek yoksa iş açılmıyor. Son beş karşılaştırılabilir örnekte altı isteğin ortanca maliyeti, en kısa yükleme süresinin %75'ini aşmamalı. Eşikler bu çalışmanın tasarım tercihleri. En çok bir düşük öncelikli işçi ve altı aday var. CPU dolu veya bellek baskısı varsa hazırlık başlamıyor. Bir çakışma veya arka arkaya iki denemede %50'nin altında isabet halinde sonraki üç geçişte işçi açılmıyor.

Önce 10 ayrı kontrol sürecinde yükleme ve istek maliyetleri ölçüldü. Bu işlemler yalnız deneyin koşullarını seçti ve karşılaştırmaya katılmadı. Gerçek uygulama geçmişi yoksa böyle bir kalibrasyon için kullanıcı bekletilmemeli. 1024 kenarlı yük kabul edildi, 256 kenarlı yük reddedildi. İşlemci ve bellek baskısı sinyalleri yapay. Sürücüden gerçek basınç okunmadı.

| Durum | Geçiş çifti | İşçi açılan | Hazır istek | Boşa hazırlık | Normal toplam | Deney toplamı |
|---|---:|---:|---:|---:|---:|---:|
| Rota aynı | 8 | 8 | 48/48 | 0 | 42,947 ms | 33,487 ms |
| Yarı eşleşme | 8 | 8 | 24/48 | 24 | 43,661 ms | 37,985 ms |
| Tümü farklı | 8 | 4 | 0/48 | 24 | 42,937 ms | 41,591 ms |
| Kısa süre | 8 | 0 | 0/48 | 0 | 24,699 ms | 25,475 ms |
| Beklenmedik kısalma | 4 | 1 | 0/24 | 1 | 12,695 ms | 13,125 ms |
| Baskı sinyali | 4 | 0 | 0/24 | 0 | 21,727 ms | 21,981 ms |

Aynı rotada toplam süre %22,0, yarı eşleşmede %13,0 düştü. Ancak süreçte ölçülen CPU çevrimleri sırasıyla %8,8 ve %22,9 arttı. Tümü farklıyken 0 isabetle ölçülen küçük zaman farkını iyileşme saymıyoruz. Kısa geçişte işçi açılmadı. Tek seferlik dizin maliyeti dahil fark %3,1 aleyhte kaldı. Önceden uzun sanılan kısa geçişte ilk çakışmayı izleyen üç hazırlık atlandı.

İşlemci sütunları, işçi için kendi çalışması boyunca ve süreç için işçi başlamadan hemen öncesinden komut kaydı bitene kadar ölçülen çevrimlerdir. Süreç sayacı Python planlayıcısını ve gönderim sonrasındaki temizliği kapsamaz. İşçinin yaptığı bazı işler süreç aralığının dışında kalabilir. İki sayacı toplamıyoruz. Bunlar CPU doluluk yüzdesi veya süre olarak yorumlanmamalı. [Microsoft'un sayaç açıklaması](https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-querythreadcycletime).

## Son iki geçişten ne öğrendik?

[Üçüncü deney](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49778917298) ana işin hangi durumları gerçekten istediğini komut kaydı ve çıktı doğrulaması sonrası bildiriyor. İlk iki geçişte daha önceki sabit sıralama var. Sonrakilerde son iki tamamlanmış geçişin ortak durumları, ilk doğrulanmış katalog sırasıyla seçiliyor. Kesişim boşsa iş açılmıyor. Gözlem, o geçişte doğrudan oluşturma yapıldığında da güncelleniyor. Gelecek isteklere seçim sırasında erişilmiyor. Her senaryo için ayrı geçmiş kullanıldı. Girdi ve çıktı maskeleri, bir geçişte gerçekten hangi çağrıların yapıldığını denetlemeye yarıyor.

Beş rota düzeni, her birinde 12 geçiş, her geçişte altı farklı ilk istek var. Üç yöntemin olası altı çalıştırma sırası ikişer kez uygulandı. Her ölçümde yeni bir süreç başlatıldı. Geçmişi yalnız Python deneyi saklıyor. Zaman hesabına her grubun başında bir dizin maliyeti ve sonrasında her kararın ve geri bildirimin ölçülen süresi eklendi. Hazırlık olmadan ölçülen gruba dizin maliyeti eklenmedi.

| 12 geçişin toplamı | Doğrudan | Sabit seçim ve süre denetimi | Son iki geçiş ve süre denetimi | Hazır istek, sabit → geçmiş | Boşa iş, sabit → geçmiş |
|---|---:|---:|---:|---:|---:|
| Baştan itibaren eşleşen | 65,835 ms | 50,727 ms | 51,323 ms | 72 → 72 | 0 → 0 |
| Baştan yarı eşleşen | 66,129 ms | 57,100 ms | 51,748 ms | 36 → 66 | 36 → 6 |
| Baştan tamamen farklı, sonra sabit | 65,307 ms | 63,145 ms | 56,572 ms | 0 → 42 | 36 → 12 |
| İki ayrık rota her defasında dönüşümlü | 66,660 ms | 55,916 ms | 65,018 ms | 36 → 6 | 36 → 6 |
| Dört geçişten sonra kalıcı değişim | 65,134 ms | 59,469 ms | 52,988 ms | 24 → 60 | 24 → 6 |
| Toplam | 329,065 ms | 286,358 ms | 277,649 ms | 168 → 246 | 132 → 30 |

- 360 isteğin sabit seçimde %46,7'si ve geçmişe göre seçimde %68,3'ü hazırdı. Sadece yapılan 276 hazırlığın 246'sı kullanıldı. Bu iki oranın paydası farklı.
- Sabit seçime kıyasla gereksiz iş %77,3, arka plan işçisinin çevrimleri %8,4, ölçülen süreç çevrimleri %5,8 azaldı. Toplam süre %3,0 kısaldı.
- Hazırlıksız duruma kıyasla toplam süre %15,6 azaldı. Aynı karşılaştırmada süreç çevrimleri %8,6 arttı. Önden hazırlamanın işlemci maliyeti devam ediyor.
- Dönüşümlü rotalarda işçi iki geçişten sonra durdu. Süreç çevrimleri sabit seçime göre %13,5 azaldı ancak süre %16,3 arttı. Bir önceki iki geçiş her senaryoda iyi bir tahmin kaynağı oluşturmuyor. Eşleşen sabit rotada da bu ek seçim %1,2 daha yavaş çıktı.
- Bu beş düzen eşit ağırlıklı ve yapay. İlk kez gelen, katalogda hiç tanımı bulunmayan bir programın maliyetini silemiyoruz. Her yeni süreçte nesneler ilk kez istense bile son iki geçişe dayanan kazanç ilk ziyaret için geçerli değil.

## Bölge değişimindeki geçici bellek

[Windows testi](engine/budget_warp.cpp) 32 grup × 12 yazma işi, en çok iki eşzamanlı grup ve iki D3D12 kuyruğu kullanıyor. Aynı gruptaki tüm işler için boyları değişen, tamamı yeniden yazılan ham tamponlar var. Her uygulamada 6.463.488 bayt okundu ve beklenen içerik denetlendi. Dört yöntemin çalıştırma sırası üç turda değiştirildi. Her turda dört sonuç özeti de aynıydı.

| Yöntem | Yeni kaynak | Yeniden kullanım | Birikimli ayrılan alan | Canlı alanın zirvesi |
|---|---:|---:|---:|---:|
| Her çıktıya yeni tampon | 384 | 0 | 24 MiB | 1.536 KiB |
| Boyutu tutanları sürekli sakla | 193 | 191 | 12,0625 MiB | 12.352 KiB |
| Grubun çıktılarını tek tampona yerleştir | 32 | 0 | 7,125 MiB | 768 KiB |
| Tek tampon ve sınırlı yeniden kullanım | 21 | 11 | 4,8125 MiB | 768 KiB |

Yeni kaynak sayısı %94,5 azaldı. En büyük pay, 12 çıktının her birini 256 bayt hizalı, çakışmayan alanlara yerleştirerek 384'ten 32'ye düşürmekten geliyor. Yeniden kullanım 32'den 21'e ayrı bir %34,4 düşüş sağladı. Tepe alanı yalnız yerleşimle yarıya indi. Boyutu uyan her şeyi elde tutmak, daha az oluşturma çağrısına rağmen tepe alanını ilk yöntemin 8,04 katına çıkardı. 768 KiB deney bütçesini oyuna uygulanacak sabit bir sınır olarak önermiyoruz.

[Havuz](engine/budget.h) her iki kuyrukta da tamamlanma işareti gelmeden tamponu tekrar vermiyor. Dört gruptur kullanılmayan tamponlar veya 12 ve 27 numaralı yapay baskı noktalarında boşta olanlar bırakılıyor. Sınır dolduğunda en uzun süredir kullanılmayan uygun tampon bırakılıyor. Güvenle yer açılamazsa deney hata veriyor. Tampon edinirken ek bekleme görülmedi. Kuyrukları sonuç doğrulaması için beklediğimiz noktalar var. Cihaz kaybı birim testinde taklit edildi.

Tablo yalnız deneydeki geçici kaynakların D3D12 tahsis büyüklüğünü gösteriyor. Ortak 768 KiB geri okuma alanı, sürücü ve nesne maliyetleri dahil değil. Oyunun toplam VRAM tüketimini veya fiziksel GPU'da yerleşik bellek miktarını ölçmedik. Düzen kısmi yazılan dokulara, farklı ömürlere ve dışarıdan gelen oyun kaynaklarına uygulanmadı.

## Oyunla gelen dosyalarda ilk kontrol

[Salt okunur tarama](engine/ue_inputs.py) ayrıntılı dizin modunda önce açıkta duran v2 arşivlerin kimliklerini topluyor. Ardından desteklenen v28 dizin satırlarının 20 baytlık başvurularını karşılaştırıyor. Tek hesaplama veya bir vertex ile bir pixel türüne uyan benzersiz başvurular ayrı sayılıyor. Kimliği boş ya da yinelenen satır, eksik program, farklı arşivlerde aynı kimlik ve diğer aşama kümeleri ayrı kategorilerde. İlk kullanım bilgisi anlamlı, istatistik anahtarı uygun ve ilk kare numarası 300 veya daha küçük olan eşleşmeler ayrıca sayılıyor. Işın izleme bu karşılaştırmanın dışında.

Yerel bağımsız kontrolde 10.000 yapay kaydın her beşincisinin programı çıkarıldı. Geri kalanlardan numarası 7'ye bölünenlerin kimliği iki arşive yazıldı. Denetim 2.000 eksik, 1.143 belirsiz, 6.857 tür eşleşmesi ve bunların içinde 3.496 erken kayıt buldu. Beklenen dağılımı tümüyle karşıladı. Program gövdeleri kasten işlevsizdi. Buna rağmen kimlikleri eşleşebildi. **Kimliğin bulunması, programın kullanılabildiğini kanıtlamıyor.** Çıktıda sürüm onayı, hazır grafik ve etkin önbellek değerlerinin üçü de kapalı kaldı. Ürün, sürücü ve oyun dosyasına yazma yok.

[Önceki dosya listesi araştırması](MOTOR-DX12.md) tam sürüm ve demoda aynı adlı Cronos kaydını gösterdi. Bu çalışma gerçek kayıt dosyasına ve onunla eşleşen shader arşivlerine erişmedi. Bu nedenle oyunda kaç durumun önceden hazırlanabileceğini bilmiyoruz.

## Tekrar ve karar

[Son Windows ve Linux koşusu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49779456899) her sistemde 42 Python testini geçti. Linux ASan ve UBSan denetiminde sekiz iş parçacığından toplam 200.000 nesne isteği, 500 sahnede 6.000 ilk istek ve bellek sınırı sınamaları geçti. Windows'ta gerçek D3D12 çağrıları WARP üzerinde çalıştı. İki ayrı koşunun ham seçim maskeleri ve süre toplamlarını da günlüklerden yeniden hesapladık. 180'er süreçte bildirilen isabet, ek iş, süre, işlemci çevrimleri ve son iki geçiş kısıtıyla uyuşmazlık çıkmadı.

| Geçmiş kullanan seçimin sonucu | İlk 180 süreç | İkinci 180 süreç |
|---|---:|---:|
| Normal toplam → geçmişle toplam | 329,065 → 277,649 ms | 229,372 → 198,368 ms |
| Normale göre toplam süre | −%15,6 | −%13,5 |
| Normale göre süreç çevrimleri | +%8,6 | +%8,6 |
| Sabit seçime göre toplam süre | −%3,0 | −%3,3 |
| Sabit seçime göre işçi çevrimleri | −%8,4 | −%9,4 |
| Sabit seçime göre süreç çevrimleri | −%5,8 | −%6,2 |
| Dönüşümlü rotada sabit seçime göre süre | +%16,3 | +%14,4 |
| Hazır karşılanan / istenen | 246/360 | 246/360 |
| Kullanılmayan / yapılan hazırlık | 30/276 | 30/276 |

Ölçüm süreleri farklı Windows makinelerinde değişebilir. Bu iki denemeden bir güven aralığı veya gerçek oyun için başarı olasılığı çıkarmıyoruz. İlk geçişe yönelik en önemli eksik, bir oyunun aynı sürümdeki önbelleğiyle programlarını, imzalarını ve grafik durumlarını eşleştirmek. Ardından o oyunun zaten yaptığı hazırlıklarla çakışan işleri ayıklayabiliriz. Ardışık kullanım bilgisinin maliyeti ve dönüşümlü rotadaki kayıp çözülmeden bu seçimi varsayılan yapmak uygun görünmüyor. Geçici tampon planını ancak yerleşim ve ömrü denetleyebildiğimiz kaynaklarda değerlendirebiliriz.

Çalışma yalnız `arastirma/asd` dalında. Ürün, kurucu, oyun ayarları, gecikme, VSync, kare çarpanı ve kuyruk ayarları değişmedi. Test paketi veya sürüm çıkarılmadı.

[İlk kullanım ve tamponlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/a62cc03685a1b7fe2b87f13cdf225930d364bf98) · [Zaman ve yük denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/141a1838a0e00854925537340f85b4f2c4c56df2) · [Geçiş geçmişi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/7afe7631918bace9fc40a5249cbe8a0379ce1008) · [Arşiv karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/a211a68ac6383b502bc3777dbfbb92b5622af60b) · [İş akışı](../.github/workflows/asd-engine.yml)
