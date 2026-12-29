# Çift taraflı açıkken düzenlenmiş yüzeyden tahmin

**Karar ret.** Düz sınırda iki güç ve üç profilin tüm pozitif dilimleri düzeldi. Bağımsız 410927 dizilerindeki 72 pozitif çiftin tamamında yeni koyu hata oluştu. Bu yüzden düz sınırdaki sonuç ürüne taşınmadı. Ölçüm, R3 ve etkin çift taraflı R4’ün ortak RenoDX aşamasıyla sınırlı. Yedek Parlak yolu, Surface ve Present çalıştırılmadı.

## Deney

[Ön kayıt](ONKAYIT.md) geliştirmeden önce yazıldı. Vulkan üzerinde 2.1.22’nin gerçek Sade V3, profil, görünüm ve SDR çözme kodu çalıştı. Ağın yerini kontrollü bir renk düzenlemesi yapan hesaplama gölgelendiricisi aldı. Enjeksiyon her ağ çağrısında yapıldı. Girişteki renk düzenlemesi temiz hedefte de var. B ve K aynı kirlenmiş ağ yanıtıyla, C ise aynı profilde çift taraflı **açık** eski temiz yolla üretildi. İstenen ışık ve temiz kontrollerde C=B. Kirletilmiş ham ağ yanıtıyla C farklı işlem aşamalarında ve farklı renk alanında. Bu deneyde aynı SDR hedefe eklenmiş bağımsız bir U olmadığından G(U,K) tanımsız. Son filtreye enjeksiyon deneyleri ayrı.

Aday yalnız laboratuvar kopyasında `look_compose` çıkışına eklendi. Açık seçimi test sunucusunun ilettiği 256 biti ve iki etkin katsayıyla doğrulandı. Geçmiş yazma kodu yerinde kaldı. Zamansal görünüm filtresi etkinse deneysel yol çalışmaz. Yeni geçiş yok.

* Sınırın iki yanında aynı malzemeyi, yinelenen ağ düzenlemesini ve kenar boyunca pozitif fazlayı arar. Dört eksen yönünde örnekler alır. Maske, temiz görüntü, beklenen renk ve sahne kimliği kullanmaz.
* İki tekdüze yüzey varsayımıyla kılavuzlu kutu süzgecinin düzenlemeye katkısını tahmin eder. Diğer tarafın oranı f, log parlaklık farkı d olduğunda katkı payı `f·ε / (ε + d²·f·(1−f))` olur. Dar ve geniş kutu sonuçlarını aynı profilin `ShapeEdit` işlemine sokar. Parlak fazlayı bu düzenlenmiş tahminle sınırlar.
* [İlk sürüm](dev1.csv) 136/144 pozitif dilim geçti. Full N 3,00 koyu tek pikselde geniş banttaki artış, ayrıntı kazancı ton kazancından büyük olduğu için koyu hata bırakıyordu. İki dozda E oranı %11,46 ve %10,61 kaldı. [İkinci sürüm](dev2.csv) bu özel durumda, yalnız merkez ve referansın hem Proxy hem Neural değerleri birebir aynıysa, gözlenen geniş bant tahmini aşıyorsa ve üç kanal da hedefi aşmıyorsa tahmini geri yükledi. Bu sürüm bağımsız sınamadan önce donduruldu. SPIR-V özeti `f315c580c0157e5e9c4c3cb5f79aabf05f18b25fe913b3cd98e851d011302aa5`.

## Sonuçlar

Düz sınırda ikinci sürümün H düşüşü %99,13–100 oldu. En yüksek E oranı %0,87. 144/144 pozitif dilim, 24/24 temiz kare ve 48/48 eksi kontrol yerel eşikleri geçti. Enjeksiyon dışındaki 20.744 piksel değişimi eski hataya denk geldi. Bu bölgede 224 hatalı piksel kaldı, daha önce temiz piksellere taşma olmadı. Aynı eski görüntülerle [önceki işaret sınırı](../origin/cap.csv) H’yi %5,28–40,22 düşürmüştü.

Bağımsız ölçümde her satır üç profil × iki güç × dört durağan karedir. Sütunlardaki H/D/E toplamları tanısaldır. Karar tek tek çiftlerden verildi. Aynı durağan sahnenin dört karesi dört farklı sahne sayılmadı.

| Geometri ve şerit | B H / D / E | K H / D / E | G(B,K) | Yalnız H ve E oranı geçti | Yeni veya artan koyu piksel | Taşma | Tam kabul |
|---|---|---|---|---|---:|---:|---:|
| Eğik, koyu 2 px | 539,41 / 1,56 / 540,97 | 25,45 / 8,40 / 33,85 | %89,91–97,72 | 16/24 | 3.944 | 1.116 | 0/24 |
| Ters sinüs, açık 5 px | 1.471,52 / 0,88 / 1.472,40 | 37,92 / 6,49 / 44,41 | %96,88–97,73 | 24/24 | 2.908 | 20 | 0/24 |
| İçbükey, koyu 9 px | 1.707,09 / 8,66 / 1.715,75 | 424,90 / 10,00 / 434,90 | %74,86–75,53 | 0/24 | 1.684 | 8 | 0/24 |

| Profil | Sade | G(B,K) aralığı | En yüksek E oranı | Yalnız H ve E oranı geçti | Koyu piksel | Taşma |
|---|---|---|---:|---:|---:|---:|
| Original | 2,00 | %74,90–97,73 | %25,23 | 8/12 | 952 | 288 |
| Original | 3,00 | %74,86–97,72 | %25,26 | 8/12 | 2.000 | 76 |
| Balanced Cinema | 2,00 | %75,37–97,61 | %24,79 | 8/12 | 1.304 | 284 |
| Balanced Cinema | 3,00 | %75,36–97,09 | %24,95 | 4/12 | 1.148 | 152 |
| Full N | 2,00 | %75,53–97,51 | %25,19 | 8/12 | 1.076 | 248 |
| Full N | 3,00 | %75,41–96,88 | %26,76 | 4/12 | 2.056 | 96 |

En düşük H kazanımı ve en yüksek E(K) içbükey sınırda Original 3,00 ile görüldü. Kare 0’da E(K) 31,2217 idi. En yüksek E oranı aynı geometride Full N 3,00 ile %26,76. En çok yeni veya artan koyu hata eğik sınırda Full N 3,00 ile 241 piksel. Her üç durumda 1–3. karelerin de değerleri aynı.

Koyu hata 72 çiftte, yeni ya da artan parlak hata 12 çiftte, önceden temiz RGB’ye taşma 32 çiftte görüldü. Bunlar kesişebilir. Toplamları sırasıyla 8.536, 772 ve 1.144 piksel gözlemidir. Şerit dışında 35.268 değişiklik ve 26.988 artık hata var. Eğik ve eğri yüzeylerde tek eksenli kutu yaklaşımı gerçek iki boyutlu karışımı tam temsil etmiyor. Dokuz piksellik geçişte görülen kesintili kalıntılar aşağıdaki enine kesitte de seçilebiliyor.

[Önceki işaret sınırı](signed.csv) aynı 72 girişte ayrı çalıştırıldı. H düşüşü %5,14–25,17, en düşük E oranı %90,73 oldu. Yeni tahminde 72/72 çiftte H ve E daha düşük, fakat tam kabul iki yöntemde de 0/72. İki düzeltme birlikte çalıştırılmadı. Önceki deneyin bantsız kontrolü çift taraflı kapalı eşini hedefliyordu. Burada çift taraflı açık eski görünümü korumak zorunlu. Bu nedenle o sınırın temiz kenarı eski kapalı çıktıya yaklaştırması burada koruma kaybı sayıldı.

**Koruma kontrolleri.** [Bağımsız sonuçlar](hold.csv) içinde temiz 72/72, eksi 72/72 ve girişte zaten bulunan renkli kenar ışığı 72/72 birebir korundu. Ayrı `wanted` satırları aynı pozitif baytların istenen emisyon olarak yorumlanmasıdır. Bunlar ek çalışma sayılmaz. Tüm 72 çift bozuldu, toplam 61.476 piksel değişti. Aynı iki doku ve ayarlarla böyle bir ışığın istenip istenmediği tek başına belirlenemiyor. Bu kontrolü kaldırmak veya gelişme yüzdesiyle telafi etmek kabul koşulunu bozar.

![Gerçek laboratuvar çıktılarının eş ölçekli karşılaştırması ve kesitleri](profile.png)

[Kesitlerin SDR RGB değerleri](profile.csv). Mavi koyu, kırmızı açık farkı gösterir. Haritadaki doyum sayısal ölçüme uygulanmadı.

## Tekrar ve kapsam

```sh
python3 -B tests/lab222/model_side223.py /tmp/model223 evidence/2.1.23/model/ONKAYIT.md
```

Linux, C++20, Vulkan başlıkları ve yükleyicisi, llvmpipe, Slang 2026.19, glslangValidator, spirv-val, NumPy ve Matplotlib gerekir. Aynı derleyici ve eski okuma özetleri zorunlu. Çalıştırmada Vulkan doğrulama katmanı ve eşzamanlama denetimi açıktı. Betik iki tekrarda fark veya önceki aşamada sapma bulursa durur. Deneysel yöntemin reddedilmesi JSON içinde ayrıca raporlanır. Betiğin normal tamamlanması görüntünün kabul edildiği anlamına gelmez.

* [İlk](dev1.json), [dondurulan](dev2.json), [bağımsız](hold.json) ve [işaret sınırı](signed.json) kayıtları kaynak, giriş, ağ ikamesi, okuma ve tablo özetlerini içerir. Dondurulan sürümde geliştirme ve bağımsız sınamada ağ giriş ve yanıtları, Sade çıktısı ve görünümün dördüncü kanalı toplam 720/720 eş. Çift taraflı kapalı görünüm ve nihai RGB 360/360 eş. Ağ çağrı sayısı, sırası ve sıfırlama denetleniyor. Geliştirme tabanı origin ve detail kayıtlarıyla aynı.
* Profil 0 Original, 1 Balanced Cinema, 2 Full N. Tablolar 2,00 ve 3,00 için her kareyi içerir. H pozitif, D eksi yöndeki mutlak luma hatasıdır. E ikisinin toplamıdır. Rec.709 luması normalize SDR kodundan hesaplanır. `span` bir satırda, `columnSpan` bir sütunda en az 1/255’lik pozitif fark sayısının en büyüğüdür. `spill` eski RGB temizken yeni hataya geçen piksel sayısıdır. Şerit dışı değişimler ayrıca kaydedildi.
* Bu çalışma gerçek oyun görüntüsü, Silver ağı, hareketli kamera, zamansal görünüm filtresi, HDR, ekran alfa ve dolgusu, GPU maliyeti veya oyun kabulü için kanıt sağlamaz. Özellikle komşu doku okumalarının maliyeti ve zamansal kararlılık ölçülmedi.
