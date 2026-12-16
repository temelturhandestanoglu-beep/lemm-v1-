# 21. aşama · Sürüm güncellendiğinde eski önbelleği ayırt etme

16 Aralık 2026 · [İlk Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49677807868) · [Doğrulama çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49679377925) · [Test edilen kod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/8f73483e2bb3103c001161c5089cbb909c17c4c3/asd) · [Windows komut ve sonuçları](kanit/49679377925-W.txt) · [Ana rapor](RAPOR.md)

**Bilinen bir sürüm ve AMD hedefi için önceden derlediğimiz dosyayı yeniden kullanabildik.** Dört sentetik profil ve üç AMD hedefiyle 12 doğru eşleşme kabul edildi. Geri kalan 132 yanlış eşleşme reddedildi. Güncelleme sırasında kasıtlı derleme hatası verildiğinde eski önbellek yeni sürüm için seçilmedi.

Bu sonuç önbellek seçimiyle sınırlı. Uygun oyun verisinin bir oyuncunun kurulumunda gerçekten bulunup bulunmadığını ve ne kadar takılmayı önleyebileceğimizi bilmiyoruz.

## Bağımsız karşılaştırma nasıl kuruldu?

[20. aşamada](ASAMA-20.md) hem izin listesini hem de denenecek veriyi aynı Windows çalışmasında üretmiştik. Bu kez izin verilen verileri önceki Windows çalışmalarına dayanarak önceden sabitledik.

1. [49672621933](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49672621933) ve [49675312626](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49675312626) numaralı iki önceki çalışmanın [DXC kayıtlarından](kanit/w-historical.txt) 16 VS, 16 PS ve 16 CS için SHA-256 özetleri alındı. Her çalışmada toplam 208.176 bayt program vardı. Bütün programların özetleri eşleşti. U ve V adını verdiğimiz iki laboratuvar sürümünün shader kimlikleri ve 64 grafik durumundan oluşan listeleri farklıydı. İkisinde de 16 compute durumu vardı.
2. [Sabitlenen girişler](w_profiles.json) dosyasında eski tohumlar ve özetler bulunuyor. [W0](w_baseline.py), kimlikleri ve içerik eşlemesini yeniden kurdu. Her liste eski C# okuyucusunun bağımsız birleşik özetiyle uyuşmalı. Üretilen shader tablosunun, grafik listesinin ve son SODB’nin SHA-256 değerlerini de önceki çalışmadaki değerle karşılaştırdık.
3. W0 ayrıca [D deneyi](ASAMA-4.md) için iki hazır grafik veritabanını inceledi. İki dosya aynı 16 shader programını kullanıyor. Her birinde 32 grafik durumu var. Derinlik biçimi 24 ve 32 bit arasında değişiyor. Bu deneyde ikisine kasıtlı olarak aynı EXE ve aynı sürüm işareti verildi.
4. [İlk Windows çalışmasının günlüğünden](kanit/49677807868-W0.txt) alınan EXE özeti, hedef başına derlenmiş değerler ile grup eşlemelerinin özetleri [ikinci sabit listeye](w_lock.json) işlendi. E0’da bağlayıcı için `/Brepro` kullanıldı. İkinci çalışma yeni üretilen dosyaları önceki özetlerle karşılaştırdı. Bir CI çalışmasından diğerine ikili dosya, SODB veya PSDB aktarılmadı.

Bu tasarım aynı kaynak kodunu ve araç zincirini kullanan ayrı üretimleri karşılaştırıyor. Gerçek bir yayıncının sürüm bildirimini veya imzasını doğrulamıyor. Yeni bir derleyici sürümüyle tekrar üretilen bir EXE farklı bir özet verirse bu dar deney durur.

## W1 · Kaynak ve sürüm

[Seçici](w_reuse.py) bildiği dört sürümü sırayla dener. Yalnızca biri dosyalarla eşleşirse dışarıdan gelen güncel sürüm bilgisiyle karşılaştırır. Böylece kendi içinde tutarlı, ancak tamamı eski olan bir klasör de reddedilebilir. Bu deneyde güncel sürüm bilgisi ve mevcut Windows kaydının durumu kontrollü girdilerdir. Gerçek mağaza sorgusu yapılmadı.

| Windows kontrolü | Sonuç |
|---|---|
| İki sürümden alınan geçerli EXE, sürüm işareti, shader tablosu ve grafik listesi | Doğru iki birleşim kabul edildi. |
| Farklı sürümlerden karıştırılmış kaynaklar | 12/12 ret |
| Tam ve kendi içinde tutarlı, ancak beklenen sürümün dışındaki dosyalar | 2/2 ret |
| Yanlış EXE, tanınmayan sürüm, başka SODB, eksik veya değişmiş grafik listesi, bekleyen işlem dosyası | 6/6 ret |
| Aynı sürüm işareti altında 24 ve 32 bit derinlik dosyalarının karşılıklı değişimi | 2/2 ret |

**Ayırt etmesi en zor örnek** iki derinlik biçimiydi. Kaydedilen 32 grafik durumunun yalnızca 16’sı örtüştü. Üç AMD hedefinde ise aynı hedef içinde 32 derlenmiş anahtarın ve 64 değerin tamamı eşleşti. Grup bağlantılarının özeti de aynıydı. Eski derlemenin içeriğini yeni profilin karşılaştırmasından tek başına geçirdiğimizde iki sürümü ayırt edemedik.

Bu gözlem, o dosyanın kullanılması hâlinde bir görüntü hatası olacağını göstermez. İki farklı girdinin incelenen derleyicide aynı çıktıya indirgenebildiğini gösterir. Deneyde kaynak eşleşmesini korumak için daha tutucu bir kural seçtik. Eski kaynakla ilişkilendirilmiş dosyanın kullanımını engelliyoruz. Bunun bedeli bazı gereksiz yeniden derlemeler olabilir.

## W2 · Hangi önbellek yeniden kullanılabilir?

[Deney kodu](phase21.py) yeni bir PSDB derlendiğinde doğrulanmış SODB özeti, EXE, profil, uygulama GUID’si, grafik ve compute sayıları, hedef aile, ABI, eklenti sürümü, araç özetleri ve temsili sürücü bilgisiyle dosyanın özetini bellekte birlikte tutar. Bu bilgi test sürecinin kontrolündedir. Kullanıcının dosyalarının yanından bir doğrulama belgesi kabul edilmez.

Dosyaları iki amaçla karşılaştırıyoruz.

- Daha önce onaylanan belirli dosyanın aynı kaldığını anlamak için dosyanın SHA-256 özeti kontrol edilir.
- Farklı derlemeler karşılaştırılırken her anahtarın iki değer türü ve içerik özeti, ayrıca grup anahtarının hangi derlenmiş anahtara bağlandığı sınanır. SQLite satır numaraları ve kayıt sırası hesaba katılmaz. Uygulama alanları, AMD ailesi, ABI, derleyici sürümü ve tablo bütünlüğü ayrıca doğrulanır.

Bu deneyde grup ile derlenmiş anahtar arasında bire bir ilişki beklenir. T deneyindeki çoktan bire birleşen veritabanlarına bu kural uygulanamaz.

| Denetim | Windows sonucu |
|---|---:|
| Önceki çalışmayla eşleşen profil ve hedef | 12/12 |
| Doğru kaynak ve hedefle dosyayı tekrar kabul | 12/12 |
| Başka profil veya hedefin kendi doğrulama kaydıyla beraber getirilmesi | 132/132 ret |
| Ayrı hata ve değişim kontrolleri | 228/228 ret |
| İşlem öncesi ve sonrası aynı kalan sentetik kaynak dizinleri | 4/4 |

228 ret içinde 48 kaynak veya cihaz uyuşmazlığı, 24 dosya değişimi, 36 hedef veya ABI sorunu, 12 grup bağlantısı değişimi, 12 eksik kayıt, 24 mevcut ya da belirsiz kayıt sahipliği, 12 yanlış kaynak SODB, 24 değişmiş araç özeti, 24 tanımsız cihaz veya sürücü bilgisi ve 12 bilinmeyen sürüm var. Grup testinde anahtarlar ile değerler korunup yalnızca iki grubun bağlantısı değiştirildi. Her birinde bağlantı özeti değişti.

İki Windows çalışmasında W0, iki sürümün her birini üç hedef için baştan derledi. Tekrar edilen altı işlemin her birinde PSDB dosyasının SHA-256 özeti değişti. Altı işlemin tamamında anahtar ve değerlerin, ayrıca grup bağlantılarının karşılaştırma özetleri önceki çalışmayla eşleşti. Özetler [ilk kayıt](kanit/49677807868-W0.txt) ve [doğrulama kaydında](kanit/49679377925-W.txt) bulunuyor.

## W3 · Tek hedefte koşullu derleme ve hata sonrası davranış

Her AMD hedefinde aynı dokuz adımı ayrı ayrı yürüttük. U ve V için SODB’ler önceden hazırlanmıştı. Bu deneyde tekrar kullanım, AMD derleyicisini yeniden başlatmadan eldeki dosyanın laboratuvar denetimlerinden geçmesi anlamına geliyor.

| Sıra | Durum | Her hedefte gözlenen davranış |
|---|---|---|
| 1 | İlk hazırlık | U derlendi. |
| 2 | Aynı sürüm ve hedef | Eldeki dosya tekrar kabul edildi. |
| 3 | Kayıt sahipliği belirsiz | Hazırlık ve kullanım atlandı. |
| 4 | V güncellemesinde kasıtlı ABI 1 | AMD derleyicisi reddetti, yeni PSDB oluşmadı. U, V için seçilmedi. |
| 5 | U tekrar geçerli sürüm olarak verildi | Önceki U korunmuştu ve tekrar kabul edildi. |
| 6 | V doğru ABI ile hazırlandı | V derlendi ve okuma doğrulaması geçince etkin aday değişti. |
| 7 | Aynı V | Yeniden derleme gerekmedi. |
| 8 | Sürücü işareti A’dan B’ye değiştirildi | V aynı gerçek araçlarla yeniden derlendi. |
| 9 | Yeni işaret aynı kaldı | Yeniden derleme gerekmedi. |

27 adımda dokuz başarılı derleme, 12 tekrar kullanım, üç atlama ve üç kasıtlı ABI reddi görüldü. Sürücü değişimini iki test işaretiyle temsil ettik. Gerçek sürücü kurulmadı, donanım veya mağaza durumu sorgulanmadı. Dosya değişimi sürecin belleğinde gerçekleştirildi. Bu deney Windows’ta kalıcı önbellek yönetimi veya yeniden başlatmadan kurtarma sağlamıyor.

### Derleme maliyeti

Hücrelerde PSDB boyutu bayt ve AMD derleme çağrısının süresi saniye cinsinden. Hata hücresindeki sayı çıkış kodu. SODB üretimi, kurulum, indirme ve sürücüde kullanım süreleri ölçüme dahil değil.

| Hedef | İlk U | Kasıtlı ABI hatası | Doğru V | Sürücü işareti değişmiş V |
|---|---:|---:|---:|---:|
| RDNA4 | 667.648 / 0,1541 | ret (2289696770) | 671.744 / 0,1511 | 675.840 / 0,1615 |
| RDNA3 | 667.648 / 0,1568 | ret (2289696770) | 667.648 / 0,1627 | 667.648 / 0,1716 |
| RDNA2 | 839.680 / 0,2470 | ret (2289696770) | 835.584 / 0,2090 | 839.680 / 0,2109 |

Her başarılı çağrıda 80 girdi vardı. W3 içinde tekrarlarla birlikte 720 girdi, sıfır PSO reddi ve toplam 1,6247 saniye başarılı derleme süresi kaydedildi. Hatalı ABI deneylerinde derleme PSO aşamasına gelmeden durdu. Üçünde de araç `The specified ABI version is not supported by the adapter family` mesajını verdi. Bu sayılar bir oyunun kurulum süresini tahmin etmek için kullanılamaz.

### Hangi güncellemede yeniden derleme gerekli?

W3 senaryosunda güncelleme sonrasını sınamak için sürücü işareti değişince bilinçli olarak yeniden derledik. Gerçek kullanımda her sürücü güncellemesi bunu gerektirmeyebilir. [Microsoft’un D3DSCR kuralı](https://microsoft.github.io/DirectX-Specs/d3d/ShaderCacheRegistrationAPI.html), bağdaştırıcı ailesinin aynı olmasını, PSDB’nin ABI değerinin desteklenen kapalı aralık içinde bulunmasını ve uygulama profili sürümlerinin üst 32 bitinin eşleşmesini arıyor. Derleyicinin sürüm numarası tek başına bu bilgiyi vermiyor.

[Önceki araştırma kodundaki](auto_manager.cpp) `exact` ve `matches` işlevlerini kaynak dosyadan alıp Linux’ta yeniden derledik. [191.160 karşılaştırmanın](kanit/w-yerel.txt) tümü ayrı bir Python hesabıyla eşleşti. Üç hedef için sekizer örnekte aynı aralık, genişleyen uyumlu aralık ve yalnız profilin alt 32 bitinin değişmesi kabul edildi. Üst 32 bitin değişmesi, ABI’nin alt veya üst sınır dışında kalması, ters aralık ve farklı aile reddedildi.

Bu, yalın uyumluluk hesabıdır. Gerçek bir uygulama kimliğiyle sürücünün desteklediği aralığı ve profil sürümünü okumadan dosyayı uyumlu sayamayız. Kaynağın ve kayıt sahipliğinin doğrulanması da gerekir. Ürün kararında her güncelleme için yeniden derleme istemeden önce bu denetimi yapmayı öneriyoruz.

## Yerel doğrulama ve bulunan hatalar

[97 sentetik SQLite veritabanında](kanit/w-sqlite-yerel.txt) iki kusur bulundu ve önceki okuyucuyla yeniden üretildi. Birinde sekiz değer dört anahtara 3/1/2/2 dağıtıldığında toplam doğru görünüyordu. Diğerinde belirli bir metin, ikili verinin özet gösterimiyle karışıyordu. Artık her anahtara tam iki ayrı tür bağlı olması gerekiyor ve metinler ile ikili veriler farklı biçimde işaretleniyor.

- 48 sıra ve satır numarası düzeni aynı karşılaştırma sonucunu verdi.
- 23 farklı grup değişimi, aynı veriler altında grup bağlantılarının özetini değiştirdi.
- Sekiz içerik değişikliğinin her biri yalnızca değer özetini değiştirdi. 16 yapısal veya kimlik hatası beklenen denetimde reddedildi. İkili verinin yerine metin konduğunda özetler artık ayrıştı.

[Ek yerel kontrol](kanit/w-yerel.txt), önceki günlüklerden çıkarılan referansları ve hazırlama kararlarını yeniden sınar. Yerel testler AMD sürücüsüne veya fiziksel GPU’ya erişmedi.

### İşlem kesintisi

Linux’ta aynı dizinde bir geçici dosya oluşturup doğrulayıcının okuyacağı dosya adını tek bir `os.replace` çağrısıyla değiştirdiğimiz ayrı bir model kurduk. Her hedefte ilk kurulum, U’dan V’ye geçiş ve V’den U’ya dönüş için yedi noktada yazıcı alt süreci kapatıldı. Dokuz normal bitiş ile birlikte toplam 72 süreç çalıştı.

- 63 kontrollü kesinti ve dokuz normal bitişten sonra 18 durumda henüz dosya yoktu. 36 durumda önceki tam dosya, 18 durumda yeni tam dosya bulundu.
- Her durumu iki sürüm için de sınadık. 144 kararın hiçbirinde kısmi veya yanlış sürüme ait dosya kabul edilmedi. Kesik veri, yanlış etiket, bilinmeyen etiket ve boş dosya için 24 deneme de reddedildi.

Doğrulayıcı üst süreçte doğru kayıtları bellekte tuttu. Alt süreç kesintisi güç kaybını, doğrulayıcının da kapanmasını veya Windows dosya sistemi davranışını ölçmüyor. Bu modelin sonuçları Windows derleme sayısına dahil edilmedi.

## Ortam ve yeniden üretim

İki GitHub Actions çalışması `windows-2025` üzerinde gerçekleşti. Görüntü `windows-2025-vs2026` sürüm `20261207.335.1`, Windows Server 2025 Datacenter yapı 26100, MSVC 19.52.37029, Python 3.12.10, Microsoft Hyper-V Video. İlk işlemci AMD EPYC 7763, ikincisi AMD EPYC 9V45 idi. Aynı sentetik EXE’nin SHA-256 özeti iki çalışmada da `5760def7cade8d99aca8c54ef24c2209f4290515c73efd9fc724f415c150befc` çıktı.

Agility SDK 1.621.0 ve AMD.ASDCompilerPlugin sürümleri NuGet üzerinden A0’daki SHA-256 özetleriyle doğrulandı. W için yeni ikili bağımlılık eklenmedi. RDNA 4 (`AMD_NAVI48:gfx1201`) ve RDNA 3 (`AMD_NAVI31:gfx1100`) hedeflerinde 32.0.32029.2010 ve ABI `9007201353795546` kullanıldı. RDNA 2 (`AMD_NAVI21:gfx1030`) hedefinde 32.0.21045.29003 ve ABI `9007200633975115` kullanıldı. ABI değerleri 64 bit hassasiyetini korumak için metin biçiminde aktarıldı.

[Dal iş akışı](../.github/workflows/asd.yml) yalnızca `arastirma/asd` dalında çalışır. D, E, U ve V adımlarından sonra geçici dizinde `python -u "$env:GITHUB_WORKSPACE\asd\w_baseline.py"` ve `python -u "$env:GITHUB_WORKSPACE\asd\phase21.py"` çalıştı. W adımlarında oyun, kurucu, D3DSCR kaydı, WARP cihazı veya fiziksel ekran kartı kullanılmadı. Eski deneyler kendi WARP ve geçici kayıt kontrollerini çalıştırdı. Önceki [A0 lisans özeti](RAPOR.md) ve [kaynak bildirimleri](NOTICE) geçerli.

## Ürün kararı

**Genel kurucuya eklemek için erken.** [Microsoft’un ASD akışında](https://learn.microsoft.com/en-us/windows/win32/direct3d12/advanced-shader-delivery) geliştirici veritabanını hazırlar ve mağaza dağıtım sürecine katılır. [Epic’in aracında](https://dev.epicgames.com/documentation/unreal-engine/generating-a-state-object-database-for-advanced-shader-delivery) grafik durumlarını almak için PSO önbelleği gerekir. Bu kılavuzlar belirli bir oyuncu kurulumunda hangi dosyaların önceden mevcut olduğunu garanti etmiyor.

- Uygunluk için yeni sürümü bağımsız olarak bildiren güvenilir bir kaynak ve ilk açılıştan önce erişilebilen onaylı veri gerekli. Tüm eski dosyalar birlikte geri geldiğinde dışarıdan güncel sürüm bilgisi yoksa tutarlı bir eski kümeyi güncel sanmak mümkün.
- [D3DSCR belirtimi](https://microsoft.github.io/DirectX-Specs/d3d/ShaderCacheRegistrationAPI.html) kurulum ve güncellemeyi ayrı olaylar olarak ele alıyor. Bir sürücü veya oyun güncellemesinden sonra burada sınadığımız yordamın kendiliğinden çalışmasını sağlayan bir bileşen yok. Tek seferlik hazırlığın gelecekteki her güncellemeyi kapsayacağı söylenemez.
- Sabitlenen 12 derleme özeti bu laboratuvarın doğruluk kontrolüdür. Henüz tanımadığımız her oyun için böyle bir referans bulunabileceğini varsaymıyoruz. Kaynağı olmayan oyun için yeni grafik durumları üretmiyoruz. Var olan mağaza kaydına müdahale etmiyoruz.

Sonraki anlamlı ölçüm, ilk kez kullanılacak gerçek grafik durumlarının hangi bölümüne oynanış olmadan erişilebildiği. Bu çalışma kapsamındaki sentetik veriler bu soruyu yanıtlayamaz. Oyun içi isabet oranı, kare süreleri, FPS, takılma azalması ve Lemmylevni ile uyumluluk bilinmiyor. Ürün, kurucu ve oyunlar bu deneyde değişmedi.
