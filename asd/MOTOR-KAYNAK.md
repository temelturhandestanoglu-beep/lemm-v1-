# Aynı oyun sürümünden shader ve tam DX12 durumlarını hazırlama

16 Aralık 2026 · [Test edilen kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/81576c8f311fcdae0e701784d559afe98eb4d4f3/asd/engine) · [Son Windows ve Linux çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49841397107) · [Ölçümler](kanit/49841397107-kaynak.txt) · [Önceki deney](MOTOR-ARSIV.md)

**DirectCraft++ 1.1.5’in açık kaynaklı grafik kodunda sekiz isteğin sekizi önceden karşılandı.** İki bağımsız uygulama yolunda çizilen sekiz küçük görüntüde 32.768 piksel eşleşti. Aynı sürümün doğrulanmış shader koduna ve grafik tarifine erişebildik. Bu oyun Unreal Engine kullanmıyor. Unreal arşiv incelemesinde ayrı bir projede dört hesaplama kaydının kaynak tablosunu bulduk, tam grafik durumu eşleşmesi elde edemedik.

## 1. Oyun kaynağından tam grafik durumuna

[Proje sürümü](https://github.com/duclam2011dz/DirectCraftPP/blob/4f1d9773811a6d8c8444c89c54867cf52fec0f43/CMakeLists.txt), [işleyici](https://github.com/duclam2011dz/DirectCraftPP/blob/4f1d9773811a6d8c8444c89c54867cf52fec0f43/src/renderer/d3d12_renderer.cpp), [shader kaynağı](https://github.com/duclam2011dz/DirectCraftPP/blob/4f1d9773811a6d8c8444c89c54867cf52fec0f43/shaders/voxel.hlsl) ve [MIT lisansı](https://github.com/duclam2011dz/DirectCraftPP/blob/4f1d9773811a6d8c8444c89c54867cf52fec0f43/LICENSE) aynı `4f1d9773811a6d8c8444c89c54867cf52fec0f43` commit’inden alındı. [Deney kodu](engine/dc_ci.py) dört dosyanın boyutu ve SHA-256 özetini denetliyor. MSVC ile yalnızca iki yöntemin gerekli bölümleri, 88–108. satırlar, geçici bir test uygulamasında derleniyor. Üst projenin oyun dosyası, derleme betikleri veya sahneleri çalıştırılmadı. [Lisans kaydı](NOTICE) depoda. Shader ikilileri ve oyun varlıkları depoda tutulmuyor.

1. Üretici, özgün `compileShader` ve `createPipeline` koduyla SM 5.0 iki vertex ve bir pixel shader derledi. Kök imzasını cihaz oluşturmadan serileştirdi. Dört ikili çıktının ve beklenen kayıt kümesinin özetleri önceki Windows işinden sabitlendi.
2. [Bağımsız Python okuyucusu](engine/dc_plan.py) sıraları ters çevrilmiş programları ve kök imzasını yalnızca onaylı özetlerden tanıdı. DX12 giriş düzenini, karıştırmayı, topolojiyi, derinliği, renk biçimini ve diğer sabit ayarları sürüme özel tariften kurdu. Beklenen durumlar gerçek referans çağrılarından önce yazıldı. Tarifi oluştururken kaynak kodu biliniyordu.
3. [Native referans](engine/dc_oracle.cpp) özgün istekleri WARP’a iletti. Ardından ayrı bir süreçte önceden hazırlanan tam tanımlarla karşılaştırdı. Hazırlanmış yolda sahne istekleri önceden oluşturulan PSO nesnelerini aldı. Bozuk uzunluk, ek bayt, tek bit değişikliği, yinelenmiş durum ve değiştirilmiş shader kontrolleri reddedildi.
4. [Çizim deneyi](engine/dc_draw.h) kendi basit geometrisini, kamerasını ve 4 × 2 dokusunu kullanıyor. 64 × 64 boyutundaki sekiz renk tamponunu bayt bayt karşılaştırdı. Yedi farklı sonuç üretildi. Tekrarlanan çizgi durumu iki kez aynı sonucu verdi. Bu test oyunun bütün görüntüsünü veya farklı bir sürücünün çıktısını doğrulamıyor.

| İşlem | Özgün sıra | Hazırlanmış yol |
|---|---:|---:|
| Önceden yapılan HLSL derlemesi | 0 | 3 |
| İstek sırasında yapılan HLSL derlemesi | 6 | 0 |
| İstek öncesinde oluşturulan PSO | 0 | 7 |
| İstek sırasında oluşturulan PSO | 8 | 0 |
| Tamamlanan istek | 8 | 8 |
| Karşılaştırılan piksel | 32.768 | 32.768 |

İlk dört istek oyunun normal başlangıcına ait. Sonraki dört istek hata ayıklamada kullanılan tel kafes görünümüne geçişi temsil ediyor. Ortak çizgi durumu dışında üç yeni durum gerekiyor. Normal açılışta yedi durumun tamamını hazırlamak gereksiz. Yukarıdaki iki modun toplamında HLSL derleme sayısı hazırlık dahil altıdan üçe indi. Yalnız açılışta üç derlemenin zamanı değişiyor.

## 2. Yalnız normal açılışta süre karşılaştırması

[Ölçüm](engine/dc_start.py) her koşul için 12 ayrı Windows süreci kullanıyor. Üç koşulun altı sıralamasını önce ileri, sonra ters sırada çalıştırdık. Her süreçte yeni bir WARP cihazı var. İlk koşul kaynak shader’ları istek sırasında derliyor. İkincisi önceden derlenmiş programları okuyor ve PSO’ları istek anında oluşturuyor. Üçüncüsü ilk dört PSO’yu da istekten önce hazırlıyor.

Zaman aralığı cihaz oluşturulduktan sonra başlıyor, normal modun `createPipeline` çağrısı bittiğinde sona eriyor. Hazır kollarda ikili programların okunması, tanım kontrolü ve erken PSO işlemleri toplama dahil. Kurulumda bir kez yapılan derleme, süreç ve cihaz başlatma, indirme, üst düzey Python doğrulamaları, AMD çevrimdışı derleme, çizim ve ekrana gönderim süreye dahil değil. Dosya ve sürücü önbellekleri temizlenmedi. Bu deneyde kare hızı veya takılma sayısı ölçülmedi.

| Yöntem | İstek öncesi | İstek anı | Toplam | Eşleştirilmiş toplam süre azalması |
|---|---:|---:|---:|---:|
| Doğrudan oluşturma | 0 ms | 17,361 ms | 17,361 ms | — |
| Yalnız shader ikilileri hazır | 0,356 ms | 1,543 ms | 1,894 ms | %89,13 |
| Shader ikilileri ve dört PSO hazır | 1,976 ms | 0,058 ms | 2,034 ms | %88,28 |

Her sütun ayrı hesaplanan ortancayı gösteriyor. Yüzdeler, her üçlüde doğrudan yönteme göre bulunan değişimlerin ortancası. Bu yüzden sütunlar tam olarak toplanmayabilir. Her iki hazırlık yöntemi de 12 grubun tamamında toplam süreyi düşürdü. Dört PSO’yu da önceden kurmak, yalnızca shader ikililerini kullanmaya göre 12 grubun ikisinde toplam süreyi kısalttı. Asıl katkısı, sahnenin çizime hazır olmayı beklediği anda yapılacak işi azaltması.

## 3. RX 9070 XT hedefli AMD denetimi

Agility SDK 1.621.0 ve AMD 32.0.32029.2010 derleyicisi `AMD_NAVI48:gfx1201` için çalıştı. Adaptör bilgisi benzetildi. Uygulama kimliği geçici laboratuvar kimliği olarak kaldı. WARP çizimleri AMD PSDB verisini tüketmedi.

| Deney | Kaynak durum | Grup | AMD anahtarı | Değer |
|---|---:|---:|---:|---:|
| İki mod birlikte | 7 | 7 | 4 | 8 |
| Oyunun çağrılarından ters sırada | 7 | 7 | 4 | 8 |
| Normal başlangıç | 4 | 4 | 4 | 8 |
| Normal başlangıç hazırken ek istekler | 3 | 3 | 3 | 6 |

[İlk çalışmada](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49839898247) grafik tanımları ve derlenen değerler eşleştiği hâlde grup karşılaştırması başarısız oldu. Her ayrı içe aktarımda grup adları yeniden P0’dan başlıyor. Ters sıralı ve parçalı derlemelerde aynı ad farklı durumlara ait olabiliyor. [Düzeltme](engine/dc_plan.py) her dosyanın kendi grup adı ve sürümünü o dosyaya verilen tam kaynak tanımıyla eşleyip sonra AMD anahtarını karşılaştırıyor. Aynı isimleri farklı içeriklerle takas eden olumsuz test de var.

[Düzeltilmiş deneyde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49840617569) ve [tekrarında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49841058012) kaynak kimlikleri 7/7, kaynak ile derlenmiş anahtar arasındaki bağlantılar 7/7 ve derlenmiş değerler 8/8 eşleşti. İlk dört durum tek başına sekiz değeri de üretti. Ek üç durumun altı değeri de ilk kümede vardı. Buna rağmen üç grafik durumu farklı pikseller veriyor. Sadece AMD anahtarına bakıp bu durumları atlamak güvenilir değil. Kurulumların aynı girdilerle ikinci çağrısı yeni derleme yapmadı. Dosyalar sisteme kaydedilmedi, iki PSDB fiziksel olarak birleştirilmedi.

## 4. Unreal Engine dosyalarında güvenilir eşleşme

[Denetleyici](engine/release_bind.py) güvenilen üreticinin verdiği sürüm, grafik profili, PSO kaydı, arşiv, harita bilgisi, kök imzası ve shader özetlerini ayrı ayrı doğruluyor. Dışarıdan okunan dosyanın kendi özetini güvenilir kabul etmiyor. [Kontrollü üretici](engine/graphic.py) kendi profilini aynı deneyde üretiyor. Gerçek oyunlar için imzalı profil dağıtımı kurulmadı. 17.771 tek bit değişikliği sıkıştırma çözülmeden reddedildi. Bu kontrolün de dosya okuma ve özet hesaplama maliyeti var.

- **4/4 hesaplama eşleşmesi.** [A2 incelemesinde](engine/ue_pair.py) aynı üçüncü taraf depo revizyonundaki SM5 önbelleğinin dört compute kimliği, 8.392 programlık proje arşivindeki tekil haritaların ön yükleme aralıklarıyla da uyuştu. Global arşivle 0/4, SM6 önbelleği ile SM5 arşivinde 0/4. Grafik kaydı ve kullanım sayacı yok. 19.766 indeksin 8.242’sinin anlamı doğrulanamadı. Olağan okuyucu bu biçimi reddetmeye devam ediyor. Bu örnek yayıncı onaylı bir oyun sürümü değil. Yalnızca tablo verisi incelendi. Kod çıkarılmadı ve çalıştırılmadı.
- **Aşama kontrolü.** [ShaderTypeInfo karşılaştırmasında](engine/ue_types.py) Plunder Party’de öğrenilen türler, GenomeTracker’ın 4.554 kaydından 4.380’inde aşamayı doğru gösterdi. 174’ünde karar verilmedi. Bu eşleşmelerin 4.045’i farklı shader kimlikleriydi. Denetim, ilk oyuna göre bilinen türlerle sınırlı.
- **Yanlış oyundan gelen eşleşme.** Önceki 48 yanıltıcı eşleşmenin 34’ü VS ve PS, 12’si compute, ikisi yalnız VS içeriyordu. 34 grafik çiftinin tamamı yabancı projede aynı shader haritasında da birlikte bulunuyordu. Türlerin ve harita üyeliğinin uyuşması tek başına oyuna ait doğru durumu belirlemiyor.

## 5. Seçici arşiv açmanın işlemci maliyeti

[Ölçüm](engine/ue_select.py) daha önceki dört sabit SM5 ve SM6 arşivini kullandı. Tam okuyucuya karşı her arşivde ilk 16, ilk 63 ve bütün shader haritaları için seçici yolu denedik. Bunlar gerçek oynanıştan tahmin edilmiş bölgeler değil. Her iki deneyde sekiz turda sıralama dengelendi. Her tur için dört arşivin işlemci süreleri toplandı. Aşağıdaki değerler bu toplamların ortancasıdır. Dosyalar bellekteydi. Tüm arşivin SHA-256 hesabı, tabloları denetleme, gerektikçe sıkıştırmayı çözme, program aşaması ve özetlerini çıkarma süreye dahil. Diskten okuma ve çözümleyiciyi derleme hariç.

| Yöntem | Program | İlk ölçüm | Tekrar |
|---|---:|---:|---:|
| Tam okuyucu | 8.741 | 383,94 ms | 348,87 ms |
| Her arşivin ilk 16 haritası | 884 | 94,38 ms | 86,69 ms |
| Her arşivin ilk 63 haritası | 3.385 | 200,76 ms | 187,29 ms |
| Seçici yol, bütün haritalar | 8.741 | 385,31 ms | 355,71 ms |

Seçilen her programın aşaması ve özeti tam taramayla eşleşti. İlk 16 haritada işlemci süresi %75,42 ve %75,15, ilk 63 haritada %47,71 ve %46,31 azaldı. Tüm haritalar istendiğinde seçici yol %0,36 ve %1,96 daha uzun sürdü. Hazır bir ihtiyaç listesi olmadan bu farkı oyuna genellemek mümkün değil.

## 6. Uygulama kararı ve tekrar üretme

Doğrulanmış profil varsa önce oyunun hazır shader programlarını kullanmak, eksik programları kurulumda hazırlamak uygun görünüyor. Yükleme sırasında işlemci payı varsa yalnızca yaklaşan sahne için gerekli ve motorun henüz hazırlamadığı durumları kurmak gerekiyor. Normal açılışta hata ayıklama görünümünün durumlarını eklemeye gerek yok. Bu karar iki ayrı deneye dayanıyor. Seçici UE okuması ve DirectCraft++ çizimleri tek oyun içinde birlikte çalıştırılmadı.

Bir UE oyununda uygulamaya geçebilmek için aynı sürümün grafik kaydıyla doğrulanmış kök imzasını eşleştirmek ve motorun bu durumları gerçekten kullandığını görmek gerekiyor. Fiziksel RX 9070 XT üzerinde aynı sahnenin ilk geçişindeki kare süreleri ve takılma sayısı ayrıca ölçülmeli. Deney yalnızca `arastirma/asd` dalında kaldı.

```sh
python3 -B -m unittest discover -s asd/engine -p 'test_*.py'
python3 -I -B asd/engine/test_release_bind.py --public ../reads
python3 -I -B asd/engine/ue_types.py ../reads
python3 -I -B asd/engine/ue_select.py ../reads
python3 -I -B asd/engine/ue_pair.py ../pairsearch/cache-meta
```

İlk komut birim testlerini çalıştırır. Dış dosya gerektiren komutlar için [arşiv kaynakları](MOTOR-ARSIV.md) ve [dosya özetleri](engine/ue_types.py) kullanılmalı. Her arşivin yanında aynı sürümün `ShaderTypeInfo-*.stinfo` dosyası `types.bin` adıyla bulunmalı. A2 örneğinin dosyaları ve özetleri [ayrı denetleyicide](engine/ue_pair.py) tanımlı. Windows ölçümleri için [iş akışının](../.github/workflows/asd-engine.yml) kurulum işi gerekli. Seçili test günlükleri ve yerel ölçüm çıktıları [kanıt dosyasında](kanit/49841397107-kaynak.txt).
