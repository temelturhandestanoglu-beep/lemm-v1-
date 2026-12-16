# 22. aşama · Güncel grafik listesi yoksa ne kadarını hazırlayabiliriz?

16 Aralık 2026 · [İlk tam Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49739485799) · [Test edilen kod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/5ffe3027ed2dd414837c16ee1a1ddaf664c6d0d5/asd) · [Komutlar ve çıktılar](kanit/49739485799-XY.txt) · [Ana rapor](RAPOR.md)

**Kendi SODB’mizi fiziksel GPU olmadan AMD PSDB’sine derleyebiliyoruz.** Buradaki soru daha dar. Güncel grafik listesi verilmezse ilk açılıştan önce doğru durumları seçebilir miyiz?

- Shader’ların hangi gruplarda birlikte bulunduğunu bilmek, bazı eşleri önceliklendirmeyi sağladı. Aynı girdiyle bir senaryoda 128/128, başka bir senaryoda 0/128 sonuç aldık.
- Shader baytları aynı kaldığında bile önceki grafik listesi yeni sentetik sürümde yalnız 17/64 eşleşme sağladı. Aynı karşılaştırmada compute durumları 16/16 eşleşti.
- Kapsamı baştan bildiğimiz sınırlı deneyde tüm 1.024 grafik durumunu önceden derlemek işe yaradı. Gerçek bir oyunda gereken durumların sayısı, erişilebilirliği ve takılma etkisi bilinmiyor.

## X · Shader haritası hangi eşleri belirliyor?

[Epic’in tablosu](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/RenderCore/FSerializedShaderArchive?application_version=5.8) ve [harita girdisi](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/RenderCore/FShaderMapEntry?application_version=5.8) birden çok shader’a başvuru taşıyabilir. Buradaki harita bir shader grubudur. Bir grubun tüm vertex ve pixel programlarının gerçekten birlikte çağrılacağı sonucunu çıkarmadık. Bunun hangi koşullarda faydalı olabileceğini sınadık.

[Deney üreticisi](phase22.py) bize ait sekiz vertex ve sekiz pixel programını, her birinde iki vertex ve iki pixel olacak biçimde sekiz gruba yerleştirdi. Tek tabloda 16 program ve 32 başvuru var. Şablon bilinçli olarak döngüsel. 64 teknik olarak uyumlu çiftin 8’i iki grupta, 16’sı bir grupta bulunuyor. Kalan 40 çift hiçbir grupta birlikte bulunmuyor.

[Okuyucu](x_maps.py) yalnız sıkıştırılmamış sentetik v2 alt kümesini kabul ediyor. [Program özetleri](x_inventory.json) önceki [Windows işinin](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49679377925/job/153024237768) DXC kayıtlarına, grup üyeliklerinin ayrı özeti ise tanımladığımız deney düzenine dayanıyor. Bunlar bir oyun yayıncısının onayını temsil etmiyor.

Üç tablonun sırasını ters çevirince plan aynı kaldı. 34 bozuk veya tutarsız girdi ile grupları yer değiştirilmiş ve kök imzası değiştirilmiş iki alternatif reddedildi. [C# kontrolü](UCheck.cs), CUE4Parse’ın iki sabitlenmiş kaynak dosyasıyla başvuruları tekrar okudu. Python ve C# aynı özeti verdi. C# ayrıca beş bozuk girdiyi reddetti. Boyut 57.868 bayt, SHA-256 `395f2127fc4891155be231b6b0bc667100d302d6d9c276b963d817540d7a554d`.

### Aynı hazırlık bütçesi

[Seçici](x_select.py) grafik listesi, rota, dosya adı veya çalıştırma geçmişi almadı. Girdi düzeni, kök imzası, üçgen topolojisi ve geri kalan sabit alanlar biliniyordu. Her çift için 2 renk biçimi × 2 MSAA ayarı × 2 karıştırma ayarı × 2 derinlik ayarı var. Derinlik açıkken D24 kullanıldı. Dört yöntemde de her çiftin varyantları aynı sabit özet sırasıyla seçildi.

| Yöntem | Ortak grup yok | 1 ortak grup | 2 ortak grup | Toplam PSO |
|---|---:|---:|---:|---:|
| Eşit dağıtım (flat) | 2 | 2 | 2 | 128 |
| Yalnız en sık eşler (focus) | 0 | 0 | 16 | 128 |
| Ortak gruba göre (shared) | 0 | 4 | 8 | 128 |
| Her çifte en az bir (guard) | 1 | 3 | 5 | 128 |

Dört aday kümesini derleyip özetlerini sabitledikten sonra ayrı WARP çağrıları yaptık. Her turda 8 çiftin her biri için 16 durum oluşturuldu. Pixel programlarını sekiz farklı biçimde kaydırarak tüm 64 çifti tam bir kez kullandık. Her turdaki iki boş cihaz kaydını karşılaştırmadan çıkardık.

| Tur başına 128 istek | Eşit | Yalnız en sık | Ortak gruba göre | En az bir |
|---|---:|---:|---:|---:|
| 2 ortak gruplu çiftler, 1 tur | 16 | 128 | 64 | 40 |
| 1 ortak gruplu çiftler, 2 turun her biri | 16 | 0 | 32 | 24 |
| Ortak grubu olmayanlar, 5 turun her biri | 16 | 0 | 0 | 8 |
| Tüm 1.024 istek | 128 | 128 | 128 | 128 |

Ham durum tanımları, SODB’deki seçili alanlar ve her hedefin AMD anahtarları aynı kesişim sayısını verdi. Her ortak anahtarın iki derlenmiş değeri de karşı profille eşleşti. Sekiz turun birleşimi [I deneyinin](phase9.py) tam listesindeki 1.024 durum ve hedef başına 2.048 derlenmiş değerle eşleşti. Veri seçim sırasında kullanılmadı.

### 40.320 eşleme için hesap

Sekiz vertex ve sekiz pixel shader’ın bire bir eşlenebildiği 8! olasılığı yukarıdaki WARP kayıtlarından hesapladık. Her çiftin 16 varyantının da istendiğini varsaydık. Bu 40.320 ayrı oyun veya Windows koşusu anlamına gelmiyor.

| Yöntem | En az / en çok (128 üzerinden) | Hiç eşleşmeyen düzen | Eşit dağıtımdan daha iyi | Ortalama |
|---|---:|---:|---:|---:|
| Eşit dağıtım | 16 / 16 | 0 | 0 | 16 |
| Yalnız en sık | 0 / 128 | 14.833 | 10.655 | 16 |
| Ortak gruba göre | 0 / 64 | 1.265 | 15.319 | 16 |
| Her çifte en az bir | 8 / 40 | 0 | 15.319 | 16 |

Bu modelde her çift eşlemelerin tam sekizde birinde kullanılıyor. Bu nedenle 128 hazırlığın ortalaması her yöntemde 16. En kötü sonucu 16’nın üzerine çıkarmak bu varsayımlarla olanaksız. Eşit yöntem bu sınırı tutturuyor. Gerçek bir uygulama her çifti eşit sıklıkta kullanmak zorunda değil. Yalnız bir varyant istenirse eşit dağıtım bile o varyantı kaçırabilir.

### Hazırlık maliyeti

| Liste | SODB bayt | RDNA 4 bayt / sn | RDNA 3 bayt / sn | RDNA 2 bayt / sn |
|---|---:|---:|---:|---:|
| Eşit 128 | 520.192 | 1.110.016 / 0,2044 | 1.187.840 / 0,2128 | 1.372.160 / 0,2398 |
| En sık 128 | 520.192 | 1.110.016 / 0,2040 | 1.187.840 / 0,2095 | 1.372.160 / 0,2360 |
| Ortak 128 | 520.192 | 1.110.016 / 0,1993 | 1.187.840 / 0,2037 | 1.372.160 / 0,2716 |
| En az bir 128 | 520.192 | 1.110.016 / 0,1984 | 1.187.840 / 0,2064 | 1.372.160 / 0,2532 |
| Tam 1.024 | 782.336 | 8.601.600 / 0,9140 | 9.195.520 / 0,9126 | 10.690.560 / 1,0432 |

Süreler yalnız AMD derleyicisi işleminin tek çalışmasına ait. Dört 128’lik listenin her biri ve tam listenin bütün kayıtları derlendi. Her hedefte başarısız PSO sayısı sıfır. Bu küçük shader’lardan ticari bir oyunun derleme süresi hesaplanamaz. Büyük bir oyunda çift ve ayar sayısı, kaynak erişimi ve karmaşıklık değişebilir.

## Y · Önceki sürümden ne kurtarılabildi?

[21. aşamadaki](ASAMA-21.md) U ve V sürümlerinin 48 shader’ı içerik olarak aynı, 48 opak kimliği farklı. [Aktarım deneyi](y_transfer.py) önceki grafik listesini, güncel shader tablosunu ve sabitlenmiş içerik özetlerini kullandı. Aşama ve SHA-256 eşitliği ile kimlikleri bağladı. Önceki PSDB’yi devreye almadı. Güncel grafik listesi aday üretimine verilmedi. İki sürüm de daha önce yayımlanmış test girdileri olduğundan bu bir gerileme kontrolüdür.

İki vertex programı çıkarıldığında sekiz grafik durumu elendi. Derinlik biçimi değişince derinlik kullanan 32 durum elendi. Yanlış veya belirsiz shader eşlemesi reddedildi. Kalan pozitif deneyde 64 grafik ve 16 compute durumuyla yeni SODB oluşturduk. Compute sonuçlarını ayırabilmek için ayrıca yalnız 16 compute durumu derledik.

| Hedef | Grafik anahtarı | Compute anahtarı | Toplam değer | Karma PSDB bayt / sn | Yalnız compute bayt / sn |
|---|---:|---:|---:|---:|---:|
| RDNA 4 | 17/64 | 16/16 | 66/160 | 671.744 / 0,2576 | 118.784 / 0,1115 |
| RDNA 3 | 17/64 | 16/16 | 66/160 | 667.648 / 0,2401 | 118.784 / 0,1171 |
| RDNA 2 | 17/64 | 16/16 | 66/160 | 835.584 / 0,2873 | 118.784 / 0,1145 |

Derleyici bütün girdileri kabul etti. V sürümüyle karşılaştırıldığında 47 gereksiz ve 47 eksik grafik durumu vardı. Ham grafik tanımlarının ve saklanan alanların kesişimi de 17 idi. Toplam SODB anahtarı kesişimi 33/80 oldu. Sonuç, compute kısmının her oyunda eksiksiz olacağını göstermez.

### Varyantları çoğaltırsak

[Ek hesap ve çalıştırılan Python kodu](kanit/y-kapsam.txt) önceki sürümdeki aynı 16 shader çifti için olası durumları [F sıralamasıyla](f_select.py) genişletiyor. Aşağıdaki satırlar küme hesabıdır. 64 üzerindeki satırlar için yeni PSDB derlemedik.

| Hazırlanan grafik tanımı | V’de karşılanan | Eksik | V listesinde kullanılmayan |
|---:|---:|---:|---:|
| 64 | 17 | 47 | 47 |
| 96 | 26 | 38 | 70 |
| 128 | 32 | 32 | 96 |
| 160 | 42 | 22 | 118 |
| 192 | 47 | 17 | 145 |
| 224 | 57 | 7 | 167 |
| 256 | 64 | 0 | 192 |

Bu iki sentetik sürümde 16 çift korunuyor. Her çifte ait 16 ayarı önceden listelersek 64 isteğin hepsini karşılamak bu nedenle mümkün. Pixel eşlerini bir sıra kaydıran karşı örnekte ise hiçbir çift korunmuyor ve 256 adayın kesişimi sıfır. Bu son karşı örnek yalnız matematiksel bir eşleme. Geçerli bir D3D12 programı olduğu sınanmadı.

## Derleyici değiştiğinde

[Microsoft örneğiyle aynı çalışmanın ana işinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49740065738/job/153226361960) önceki sürüm kontrolü `W pinned EXE mismatch` hatasıyla durdu. İmaj 20261207.335.1’den 20261213.340.1’e, MSVC 19.52.37029’dan 19.52.37032’ye değişti. Derleyiciyle birlikte imajın da değişmesi nedeniyle tek etkenin derleyici olduğunu bilmiyoruz. Laboratuvarın C++ kaynağı aynıydı. `/Brepro` kullanılırken bile EXE özeti değişti.

| W0 gözlemi | EXE SHA-256 |
|---|---|
| [Önceki imaj](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49679377925/job/153024237768) | `5760def7cade8d99aca8c54ef24c2209f4290515c73efd9fc724f415c150befc` |
| [Yeni imaj](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49740065738/job/153226361960) | `073ed81a2ddccc4e21b4c60bdd97d886de118792eae4ea5831c8f9efd5bf87c6` |

Önce iki sentetik sürümün SODB özetlerini ve 12 hedef/profil birleşiminin derlenmiş içerik ve grup özetlerini karşılaştırdık. İki işte de aynı sonuç çıktı. [İzin listesine](w_lock.json) bu iki EXE’yi ayrı girdiler olarak aldık. [W kontrolü](phase21.py) denenen kaynak klasörlerini okumadan önce CI’ın kendi laboratuvar EXE’siyle tek bir girdiyi seçer. Eşleşme bulunamazsa veya birden fazlaysa durur. Bir EXE için doğrulanmış çıktı öbürü adına kabul edilmez.

[Yerel kontrol ve Windows günlükleri](kanit/w-derleyici.txt) 128 değiştirilmiş özetin ve iki bilinen EXE arasındaki sekiz hatalı eşlemenin yerelde reddedildiğini gösteriyor. Yerel denemeler kimlik denetimiyle sınırlı. [Düzeltmeden sonraki Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49740742186) aynı denetimi tekrar çalıştırdı. Bu son koşuya eski imaj ve 19.52.37029 geldi. 12 doğru, 132 yanlış eşleme ile 240 olumsuz kontrol geçti. 19.52.37032 için yeni özeti yerelde doğruladık. Düzeltmeden sonra o imajda tüm iş akışının sonucu bilinmiyor. Bilinmeyen üçüncü bir derleme hâlâ durdurulur.

Son çalışmada ana işin 53, Microsoft örneğinin 8 adımı başarılıydı. J, M, K4 ve K5 sonunda bekleyen temizlik işareti görülmedi. X ve Y için 8 turdaki 32 yöntem karşılaştırması dahil 48 sonuç satırı ilk başarıyla aynıydı. [Son kod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/1a0838a6fee27f2a79a17e86f172547299819362/asd) yalnız araştırma dalında bulunuyor.

**Sonraki doğrulama.** [24. aşamada](ASAMA-24.md) ana laboratuvar 19.52.37029 ve 19.52.37032 ile ayrı Windows koşularında başarıyla tamamlandı. Yukarıdaki yeni imaj belirsizliği giderildi.

## Çalıştırma ve karar

[İş akışı](../.github/workflows/asd.yml) yalnız `arastirma/asd` dalında çalışır. X ve Y önceki laboratuvarın geçici dosyalarını kullanır. `windows-2025` üzerinde Windows Server 2025 yapı 26100, Intel Xeon Platinum 8573C, Microsoft Hyper-V Video, Microsoft Basic Render Driver, Python 3.12.10, .NET 10.0.404 ve DXC 10.0.26100.0 kullanıldı. Dış ikili paketlerin sürüm, lisans ve SHA-256 kayıtları [A0 bölümünde](RAPOR.md) yer alıyor. Agility SDK 1.621.0, RDNA 4 ve 3 için AMD 32.0.32029.2010, RDNA 2 için AMD 32.0.21045.29003 kullanıldı. [NOTICE](NOTICE) iki C# dosyasının sabitlenmiş Apache-2.0 kaynağını gösterir.

Sırasıyla `python -u "$env:GITHUB_WORKSPACE\asd\phase22.py"` ve `python -u "$env:GITHUB_WORKSPACE\asd\y_transfer.py"` çalıştı. X, WARP toplama ayarlarını kapattı ve uygulama listesini boş doğruladı. Y kendi geçici dizinini temizledi. Önceki testlerin geçici kayıt kontrolleri de geçti. X ve Y D3DSCR kaydı yapmadı.

**Karar.** Harita sıklığı ve eski sürüm bilgisi aday sıralamak için kullanılabilir. Tek başına bunlara dayanarak genel bir düzeltmeyi otomatik açmayı önermiyorum. Kapsamın bağımsız olarak bilindiği yerde tüm izinli varyantları tek seferde hazırlamak daha öngörülebilir. [23. aşamada](ASAMA-23.md) bunu gerçek bir açık kaynak örneğinin bilinen ayarlarıyla sınadık. Bir ticari oyunun gerekli veriyi sağlayıp sağlamadığı, gerçek isabet, kare süresi, FPS ve takılma etkisi bilinmiyor.
