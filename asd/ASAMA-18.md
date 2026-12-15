# ASD araştırması · Tek dosyada birleşik grafik durumları

16 Aralık 2026 · [Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49668641330) · [Sınanan kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/c2475488887e9930af982f73762b2ab9e3b68d9e/asd) · [Komutlar ve kanıt](kanit/49668641330-T.txt) · [Ana rapor](RAPOR.md)

**4.800 adayla kapsam içindeki 128 isteğin tamamı birebir eşleşti.** 960 adaylı önceki dosyada sonuç 16 / 128 oldu. Daha büyük veritabanı ek AMD çıktı anahtarı üretmedi. Her iki dosyada da bilerek dışarıda bırakılan 64 isteğin tamamı için aynı derlenmiş anahtar ve içerik bulundu. Yalnızca çıktı anahtarlarını saymak, hazırlığın kapsamını olduğundan fazla gösterebilir.

## T · Hangi koşulları değiştirdik?

[Önceki deneyde](ASAMA-17.md) 960 aday bazı isteklerde tam grafik tanımı eşleşmeden aynı AMD çıktısını sağladı. Bu kez grafik tanımının kendisini de kapsayacak üç ayarı birlikte genişlettik. Aynı çalışmada 960 adaylı temel dosya da tekrar oluşturuldu. Her iki yöntem aynı shader baytlarını ve aynı açık kök imzalarını kullandı.

[Seçim](s_plan.py) yalnız bu laboratuvardaki 8 vertex ve 8 pixel shader’ından 24 uygun çift üretiyor. Beş renk hedefi RGBA8, FP16, 10 bit, BGRA8 ve sRGB. Örnek sayısı 1 veya 4. Renk karıştırma açık ya da kapalı. Girdi düzeni, örnek kalitesi, topoloji ve diğer ayarlar sabit.

| Seçenek | Temel | Genişletilmiş |
|---|---:|---:|
| Uyumlu çift | 24 | 24 |
| Renk biçimi | 5 | 5 |
| Örnekleme | 2 | 2 |
| Karıştırma | 2 | 2 |
| Yüz eleme | 1 | 2 |
| Derinlik seçeneği | 2 | 5 |
| Çift başına grafik durumu | 40 | 200 |
| Toplam grafik durumu | 960 | 4.800 |

Derinlik kapalıyken tek seçenek var. Açıkken D24 veya D32 ile küçük eşit ya da büyük eşit karşılaştırmaları birleşiyor. Yüz eleme kapalı veya arka yüz eleme açık. **Ön yüz eleme bilinçli olarak dışarıda bırakıldı.** Bu seçim, eşleşme kontrolünün hatalı olumlu sonuç üretip üretmediğini sınar.

[C++ üreticisi](phase4.h) 960 kaynak kaydını bir kez okuyor. Her grafik tanımını bellekte genişletip `StorePipelineStateDesc` ile aynı SODB’ye yazıyor. 16 MiB aktarım sınırı değişmedi. Her varyasyon için shader baytlarını yeniden taşımak gerekmedi. [Bağımsız kontrol](phase18.py) ham kaydın yüz eleme, karşılaştırma ve derinlik biçimi alanlarını ayrı bir yöntemle değiştirip 764 baytlık tanım kümelerini karşılaştırıyor. İki üretim yolunda 4.800 ayrı tanımın tamamı eşleşti.

## Üç rotayı iki kez nasıl sınadık?

Seçicinin bildiği sınırlar ile üretilen isteklerin ayrımını korumak için veritabanlarının SHA-256 özetleri önce sabitlendi. Ardından [rota üreticisi](t_routes.py) hem aynı hem farklı gömülü köklerin bulunduğu 14 olası bire bir eşlemeyi kendi testinde doğruladı. Windows’ta önce ilk denemenin `3774484567874326635` tohumu tekrarlandı. Sonra bu çalışma kimliğinden üretilen `6486418767653631995` tohumu kullanıldı. İkisinde de üç ayrı senaryo sınandı. İkinci seçimde sekiz çiftin ikisi değişti.

İlk 8 istekte sekiz farklı VS ve sekiz farklı PS var. İlk küme hem beş biçimi hem de 4× örnekleme, karıştırma, arka yüz eleme ve ters derinliği aynı anda kullanan bir durumu içeriyor. Sonraki 24 istek aynı çiftler için ek ayarlar deniyor. İlk ve sonraki kümeler, kapsam kontrolü için ayrı yazılım aygıtlarında yakalandı. Çalışma zamanında PSO oluşturma süresi ölçülmedi. Rotalar arasında bazı durumlar tekrar ediliyor.

Aşağıdaki sayılar iki denemenin toplamını gösteriyor. İlk iki sütunda tam tanıma, son iki sütunda derlenmiş anahtar ve içeriğe göre karşılanan istek sayısı var. Üç AMD hedefinde sonuç aynı. Her satırda 16 ilk istek ve 48 sonraki istek bulunuyor.

| Senaryo | 960 tam | 4.800 tam | 960 çıktı | 4.800 çıktı |
|---|---:|---:|---:|---:|
| D24 ve birleşik ayarlar | 16 / 64 | 64 / 64 | 64 / 64 | 64 / 64 |
| D32 ve birleşik ayarlar | 0 / 64 | 64 / 64 | 64 / 64 | 64 / 64 |
| Ön yüz eleme, kapsam dışı | 0 / 64 | 0 / 64 | 64 / 64 | 64 / 64 |

D24 ve D32 rotalarında derinliği kapalı olan istekler de var. Aynı tanım birden fazla rotada yer alabiliyor. İstek listelerindeki shader çifti, örnek sayısı, karıştırma, renk biçimi, yüz eleme, derinlik karşılaştırması ve etkin derinlik biçimini tekilleştirdiğimizde kapsam içinde 106 farklı durum, dışarıda 61 farklı durum var. 960 aday, kapsamdaki farklı durumların 14’üyle birebir eşleşti. 4.800 adayın karşılığı 106 oldu.

**İlk deneme ve düzeltme.** [İlk çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49667495396) grafik durumları derlendikten sonra `T duplicate reference key` hatasıyla durdu. Denetim her isteğin farklı bir çıktı anahtarı üreteceğini varsayıyordu. D24 rotasının sonraki 24 isteği için 23 anahtar vardı. Düzeltme, PSDB içindeki `groups.valuekeyid` ile `keys.keyid` bağlantısını izliyor. Her girdi grubunu tek tek sayıyor, ayrı WARP kontrolünden bilinen iki ek grubu ayırıyor ve kalan her anahtarın iki değerini de kontrol ediyor. İlk örnekteki 24 istek ve 23 anahtar artık özel olarak doğrulanıyor. Yeni örnekte 24 istek için 24 anahtar görüldü.

Kanıttaki `T COVER` satırlarında örneğin `RDNA4=24/23`, 23 ayrı eşleşen anahtara bağlı 24 isteği gösteriyor. Bu bir başarı yüzdesi değildir. `T GROUPS` satırındaki `(2, 1)`, iki grubun bağlandığı bir anahtar anlamına geliyor.

**Ölçüm sınırı.** WARP ile bağımsız oluşturulan grafik tanımını önce bayt düzeyinde aradık. İkinci kontrolde aynı AMD ailesinin çıktı anahtarına bağlı iki değerin türü ve içerik özeti de eşleşmeliydi. Bir AMD anahtarına farklı kaynak grupları bağlanabiliyor. Eşitlik, gerçek sürücünün hangi girişe isabet vereceğini veya kare süresini göstermez.

## Derleme ve dosya maliyeti

Windows Server 2025 Datacenter 26100, görüntü 20261207.335.1, AMD EPYC 7763 64-Core Processor, Hyper-V Video ve WARP. Her hücrede PSDB boyutu bayt, çevrimdışı derleme süresi saniye cinsinden verildi. İki satır aynı Windows çalışmasına ait. Her süre tek ölçüm.

| Aday | SODB bayt | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|
| 960 | 741.376 | 8.937.472 / 0,7884 | 8.982.528 / 0,7854 | 10.027.008 / 0,8672 |
| 4.800 | 1.785.856 | 9.084.928 / 1,9081 | 9.031.680 / 1,8247 | 10.186.752 / 2,4700 |

RDNA 4 hedefinde aday sayısı beş katına çıkarken PSDB boyutu %1,65 büyüdü. Derleme süresi öncekinin 2,42 katı oldu. Üç hedefin her birinde 480 anahtara ikişer grup, diğer 480 anahtara sekizer grup bağlıydı. Hedef başına 960 anahtar ve bunlara bağlı 1.920 değer, 960 adaylı dosyadaki tür ve içerik özetleriyle aynı kaldı. Girdi gruplarının sayısı ve dosya boyutları değişti.

T adımında 4.800 aday ve 12 referans yakalamasının 216 girdisi WARP üzerinde tekrar oluşturuldu. 216 girdinin 192’si rota istekleri, 24’ü boş aygıt kayıtlarıydı. Toplam 5.016 WARP oluşturmasında hata yok. Üç hedefte 39 derlemede tekrarlar dahil 15.048 girdi işlendi, ret sayısı 0. Aday dosyalarının deneyden önceki ve sonraki SHA-256 özetleri aynı kaldı.

[İş akışı](../.github/workflows/asd.yml) yalnız `arastirma/asd` dalında. `call asd\build.cmd p5` ve S’den sonra `python -u "$env:GITHUB_WORKSPACE\asd\phase18.py"` çalıştı. T adımında yakalama sonrasında ayarlar sıfırlandı. S ve T deneylerinde D3DSCR kaydı yapılmadı. İş akışındaki önceki geçici kayıt testleri kendi temizliklerini doğruladı. [A0 lisans ve paket özetleri](RAPOR.md) ile [kaynak bildirimi](NOTICE) geçerli. T’de yeni dış paket yok.

## Ürüne geçiş kararı

Bu deneyin incelediği 24 çift, bağlı kaynak kullanmayan küçük ve bilinen bir evrenden geliyor. Bir oyun dosyasında kullanılabilir shader’ların, imzaların ve render ayarlarının bulunup bulunmayacağı bilinmiyor. Çift başına 200 adayın her oyuna uygulanması ciddi derleme ve depolama maliyetine yol açabilir. Bilinen uygulama durumları ve gerçekten kullanılabilen yerel veriler önce gelmeli. Yeni bir renk biçimi veya farklı bir bağlama düzeni tek başına kapsamı değiştirebilir.

**Bir sonraki karar için öneri.** Önce izinli bir hedefte, oyun açılmadan doğru sürümle eşleşen hazır grafik tanımları, shader baytları ve kök imzaları bulunabiliyor mu kontrol edilmeli. Eksik veriyi rastgele ayar kombinasyonlarıyla tamamlamak yerine, güvenilir tanımlar ayrı sayılmalı ve hazırlık maliyeti ölçülmeli. Yeterli veri varsa aynı rota, aynı sürücü ve karşılaştırılabilir önbellek koşullarında hazırlık açık ve kapalı oynanmalı. Test sırası değiştirilerek tekrar edilmeli. Karar için ilk kez karşılaşılan sahnelerdeki uzun kare sayısı, bu karelerdeki PSO oluşturma süreleri ve kare sürelerinin 99. yüzdelik değeri birlikte izlenmeli. Hazırlığın ilk oynanıştan önce tamamlanması hedefi nedeniyle, önceden oynanmış rotadan toplanan veriler bu deneye girdi olmamalı.

Oyun desteği, FPS, takılma etkisi, Lemmylevni ile birlikte çalışma ve sürücü güncellemesi sonrası sonuç bilinmiyor. Bu çalışmada kurucu, oyun içi menü veya üretim dalı değişmedi.
