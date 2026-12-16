# İlk kullanımı iki ayrı oyun kaydında sınama

16 Aralık 2026 · [Araştırma kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/a97fbc134b6bf5b9a037e5b96449da1f1707f224/asd) · [Seçilmiş kayıtlar ve ölçümler](kanit/49883700369-iki-kayit.txt)

**Karar** — Hazırlanmış tam DX12 durumlarını tekrar kullanmak ve tamamlanmış geçici tamponları boyut sınırı içinde değerlendirmek sonraki deneyde kalıyor. Grafik durumlarının sırasını tahmin eden yöntem deneysel kalıyor. Kullanıcının oyununda kare süresi, takılma sayısı veya VRAM kazancı ölçülmedi. Ürün dalı ve gecikme ayarları değişmedi.

## Aynı oyunda ilk kullanım ne kadar kayıyor?

[ActionRoguelike’ın eski kaydında](https://github.com/tomlooman/ActionRoguelike/tree/d554f7e2ddf4d30869a517ef3079f5dbc81a15d7/CollectedPSOs) 154 grafik, 232 hesaplama durumu var. [İkinci kayıtta](https://github.com/tomlooman/ActionRoguelike/tree/42a9f05f678373fddc86346b1470e3147d14ace9/CollectedPSOs) sayılar 90 ve 231. İki farklı kayıt kimliği, iki farklı oyun SHK dosyası ve aynı içerikli iki global SHK doğrulandı. İlk kaydın 433, ikincinin 340 ayrı shader başvurusu kendi kimlik tablolarında bulundu. Tip, dizin anahtarı ve serileştirilmiş gövdenin SHA-256 değeriyle karşılaştırınca ikinci kaydın 321 durumunun tamamı ilk kayıtta bulunuyor. Tersi yönde 65 eksik var. Bu kontrol, çalıştırılabilir shader veya sürümler arası uyumluluk sağlamıyor.

| Pencere | Eski kayıtta | Yeni kayıtta | İki kayıtta aynı aralıkta | Yeni kaydın kapsanan kısmı |
|---|---:|---:|---:|---:|
| Grafik, sayaç 0 | 102 | 71 | 71 | %100 |
| Grafik, 1–60 | 1 | 1 | 0 | %0 |
| Grafik, 1–300 | 1 | 4 | 0 | %0 |
| Grafik, 1–1.800 | 45 | 12 | 9 | %75 |
| Hesaplama, 1–60 | 23 | 23 | 22 | %95,65 |

Her satır ilk kullanım sayacını esas alır. Aralıklar iç içe geçtiği için toplanmaz. Sayaç 0, görünen ilk kare veya kanıtlanmış bir takılma anlamına gelmez. Grafiklerde 0–300 aralığına tek parça bakınca 71/75 (%94,67) çıkar. Bu 71’in hepsi sayaç 0’da.

Yeni kayıtta 4. karedeki grafik durumu eskisinde 630. karedeydi. 287. karedekiler eskisinde 624, 662 ve 662’deydi. Yalnız aynı zaman diliminde aramak dördünü de kaçırdı.

## İşlemci yüküyle sınırlandırılmış sıra

[Seçim deneyi](engine/seed_trial.py) ve [C++ kontrolü](engine/seed_window.h) her çalışmada önce kaynak listesiyle sıralamayı sabitliyor. Diğer kaydın gelecekteki istekleri sıralamaya girmiyor. Sayaç 0’daki eski durumlar hazırlık listesinden çıkarılıyor. Gerçek isteği gelmiş bir durum için yeni iş başlatılmıyor. Sahipliği veya hazırlanmakta olduğu doğrulanan bir giriş de eleniyor. İşlemci örneği eskiyse veya bellek izni yoksa yeni iş başlamıyor. Başlamış sürücü çağrılarını durdurmaya çalışmıyoruz.

- İlk yöntem 1–60 aralığında ilk kullanılan 24 duruma bakıyor, bu gruptaki en geç ilk isteğin zamanında yeni işleri kesiyor.
- Kronolojik kontrol 32 adaya kadar ilk istek zamanına göre sıralıyor. Eşitlikte yüksek kullanım sayısını, ardından dizin anahtarını kullanıyor.
- Karma yöntem ilk 60 karedeki grubu koruyor. Kalan yerleri önce daha sonraki grafik durumlarıyla, sonra kalan hesaplama durumlarıyla dolduruyor. Bu iki planda yeni iş başlatma penceresi 60. karede kapanıyor, sonuçlar 300. kareye kadar izleniyor.

[Linux deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49883700369) 2 yön × 3 plan × 4 başlangıç aralığı × 2 temel kare hızı × 3 iş maliyeti × 4 işlemci yükü ile 576 koşulu sınadı. C++ kodunun her milisaniyede verdiği kararlar bağımsız Python hesabıyla örtüştü. Ek olarak rastgele 4.096 yapay girdi de aynı sonucu verdi. Bir iş kullanıldığı anda bitiyorsa geç kalmış sayılıyor.

Aşağıdaki örnek, eski kayıttan yenisine 30 temel FPS, iş başına 8 ms, sayaç başlamadan önce kullanılabilen 500 ms ve tek çalışan varsayıyor. Bu 500 ms deney girdisi. Oyuna bekleme eklenmedi. Üretilmiş kareler hesaba katılmadı.

| İşlemci yükü | Karma planda başlatılan | 1–60 zamanında / 24 | 1–300 zamanında / 27 | Bunların içindeki grafik / 4 | 300’e kadar kullanılmayan |
|---|---:|---:|---:|---:|---:|
| %30 | 31 | 23 | 26 | 4 | 5 |
| %60 | 23 | 15 | 18 | 3 | 5 |
| %75 | 13 | 5 | 8 | 3 | 5 |
| %90 | 0 | 0 | 0 | 0 | 0 |

%30 yükte kronolojik kontrol 24/27, karma plan 26/27 oldu. 96 koşulun 72’sinde iki ek grafik durumu yetişti, 24’ünde fark çıkmadı. Ters yönde 96 koşulun tamamında sonuçlar aynıydı. Ters yöndeki ilk grafik durumunun kimliği kaynak kayıtta yok. Bu iki kaydı inceledikten sonra grafik önceliğini seçtik. Bağımsız bir üçüncü kayıt olmadan bu oranı başka bir rotaya taşımıyoruz.

Önceki [tek kayıt deneyi](engine/first_profile.py) ayrı bir kontrol. Beş dosyanın yalnız birinde eksiksiz ilk kullanım verisi vardı. Sekiz yuva ve iş başına sekiz kare varsayımında 78 sonraki isteğin 5’i kör sırayla, 40’ı gözlenenleri eleyerek ve 24’ü ortak shader önceliğiyle yetişti. Dizin 32 şekilde karıştırıldığında 40 olan sayı ortalama 21,375 oldu. Aynı kaydı hem liste hem değerlendirme için kullanmak iyimser sonuç verebilir.

## Bir shader hangi grafik durumunu kanıtlar?

[Dört UE arşivinde](MOTOR-ARSIV.md) 8.741 kaydın 5.069’unda DXIL PSV0 kaynak tablosu okundu. UE içindeki beş baytlık alanın son dört sayısı bu örneklerde `space0` üst sınırlarıyla eşleşti. [Yeni denetim](engine/ue_resources.py) aşamayı, kayıt sınıfını, aralığı ve register space değerini ayrı kontrol ediyor.

- SM6 vertex ve pixel shader’ları içinde yalnız `space0` kullanan bir aday 209/3.303 kayıtta (%6,33) eksik kalıyor. 131 vertex shader ayrıca `b0, space3` istiyor. 78 pixel shader’da `space1000` içinde toplam 134 sampler aralığı var. Tekilleştirince 209/3.194 farklı program etkileniyor.
- 332 aşama ve sayaç grubunun 93’ünde ayrıntılı kaynak bilgisi değişiyor. Yalnız register sınıfı, alanı ve aralığıyla bakıldığında bu gruplarda farklı yerleşim görülmedi. 93 sayısından farklı kök imzası adedi çıkarılamaz.
- PSV bulunmayan 2.338 SM5 vertex ve pixel kaydı için karar yok. Dört arşivde gömülü kök imzası bulunmadı. Denetim eksik adayı eleyebilir. Bu UE verilerinden onaylanan kök ve üretilen PSO sayısı sıfır.

[WARP karşı deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49883279666) aynı DXIL’i iki ayrı kök imzasıyla kullandı. Sabit tampon ve doku tablosunun yerlerini değiştirip çizim komutlarını buna göre bağlayınca 7 çizimin 28.672 pikseli eşleşti. Önbellek ikinci kökü ilk kökün yerine geçirmedi. Doğru bağlama sırasını motorun kendi verisinden almak gerekiyor.

## İki tam DX12 kaydından beş ek durum

[Windows deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49883700369) [DirectCraft++ 1.1.5’in sabitlenmiş kaynak profiliyle](MOTOR-KAYNAK.md) yapıldı. İki satırlı SODB’yi laboratuvarda, normal ve paketli vertex biçimlerini kullanan iki gerçek kaynak isteğinden oluşturduk. Bu dosya oyunun kurulumundan alınmadı.

1. [Bağımsız SDK okuyucusu](engine/dc_read.cpp) uygulama kimliği ve akışları doğrulanan geçici kopyadan bir serileştirilmiş kök ve üç farklı SM5 shader çıkardı. Girdi sırası ters çevrildi.
2. [Geri yükleyici](engine/dc_recover.py) bu baytların her birini kaynağı ve sürümü bilinen özetle karşılaştırdı. Sabit grafik ayarları [oyunun kaynak kodundan önceden çıkarılmış tariften](engine/dc_plan.py) geldi. İki satırda olmayan beş ek PSO hazırlandı. Yeni bir shader programı tahmin edilmedi.
3. Yeni dizinde HLSL ve eski referans dosyası olmadan sekiz isteğin sırası yeniden üretildi. Yedi ayrı PSO, bir tekrar ve sekiz doğru yanıt alındı. 32.768 piksel eşleşti. Doğrulama anında HLSL derleme sayısı sıfır. Ters istek sırası reddedildi.
4. AMD’nin gerçek çevrimdışı derleyicisiyle NAVI48 hedefi için iki önceden hazırlanmış PSO ayrı kanıtla doğrulandı. Yalnız kalan beş kaynak durumu gönderildi. Birleşik yedi kaynak, grup bağlantıları ve değerler tam çalışmayla eşleşti. İki parçanın bazı derlenmiş değerleri ortak. Aynı durumun tekrar gönderilmesini engellemek, sürücünün içindeki tüm ortak işi ortadan kaldırdığımız anlamına gelmez.

[AMD derleyici tablosu](https://gpuopen.com/advanced-shader-delivery-compiler/) ve [NuGet](https://www.nuget.org/packages/AMD.ASDCompilerPlugin/32.0.32029.2010) üzerinden doğrulanan sürüm 32.0.32029.2010, RDNA 4 için 26.11.2 ile eşleştiriliyor. [26.12.1 sürücü notundaki](https://www.amd.com/en/resources/support-articles/release-notes/RN-RAD-WIN-26-12-1.html) 32.0.32031.5009 yalnız uyumluluk benzetiminde kullanıldı. Sürücü değişince eski kurulum kanıtı doğrudan kabul edilmedi. Hedef bilgisayarda uyumluluk sorgusu, kayıt ve oyun tüketimi yapılmadı.

## İşlemci maliyeti ve ilk çağrı

[Deney 1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49881301390) · [Deney 2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49881927712) · [Deney 3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49882351074) · [Deney 4](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49883279666)

Klasik PSO’ları kullanan üç yöntem için 4 koşu × 3 yük × 12 sıra × 3 yöntem = 432 ayrı WARP süreci. Her grupta üç yöntemin altı sıralaması hem ileri hem geri yürütüldü. Bu 432 süreç yalnız `INDEX_RUN` satırlarını içeriyor. [Önceki deneydeki](MOTOR-PGP.md) diğer gruplar toplamın dışında.

[Yeni indeks](pgp/index.h) ilk dört durumu hazırlarken cihaza ve kök nesnesine güçlü başvuru ile shader, imza ve giriş semantiği kopyalarını tutuyor. Çağrıda yeniden serileştirme ve SHA-1 hesabı yok. Tam eşleşme bulunamazsa klasik oluşturma devreye giriyor. Kapsam tek renk hedefli, kapalı deney sahnesi. 11 olumsuz denetim, başka adrese taşınmış aynı veri ve 64 görüntüde 262.144 piksel eşleşmesi geçti. Hata ayıklama katmanı 356 derinlik biçimi bildirimi ve sıfır hata kaydetti.

| İstek | Klasik çağrılar | Eski ön filtreli çağrılar | Yeni çağrılar | Yeni hazırlık | Yeni toplam | Klasik toplama göre | Eski yönteme göre CPU çevrimi |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 1.264,15 µs | 90,30 µs | 3,00 µs | 1.291,45 µs | 1.294,50 µs | +%2,11 | −%11,74 |
| 7 | 1.293,25 µs | 122,35 µs | 36,30 µs | 1.267,85 µs | 1.302,60 µs | +%0,25 | −%11,67 |
| 64 | 1.897,80 µs | 726,85 µs | 642,25 µs | 1.271,00 µs | 1.924,45 µs | +%1,17 | −%8,41 |

Süreler ayrı ayrı ortancalardır. Yüzdeler 48 eşleştirilmiş oranın ortancasıdır. Dört çağrıda ilk tek istek 684,9 µs’den 1,2 µs’ye indi. Eski ön filtreye göre toplam süre 46/48 karşılaştırmada daha kısa. Klasik yönteme göre 14/48 karşılaştırmada daha kısa, süreç çevrimleri ortanca %1,70 daha yüksek. Faydası, mevcut boş zaman varsa işi ilk kullanımın dışına taşımak. WARP süresi bir oyunda kaç karenin takılacağını ölçmüyor.

## Değişken bellek ihtiyacı

[Geçici tampon deneyi](engine/transition_pool.h) iki kuyrukta da işi tamamlanmış tamponu, yeni ihtiyacın hizalanmış boyutunu en fazla %25 aşıyorsa yeniden kullanıyor. Bellek baskısında ve üçlü döngüde tam boyut tercih ediliyor. Tek bir kuyruğun tamamlanması serbest bırakmaya yetmiyor.

| Yapay yük, her biri 4.096 tohum | Eski oluşturma | Yeni oluşturma | Daha iyi / aynı / kötü |
|---|---:|---:|---:|
| Değişken bölgeler | 90.338 | 73.081 | 4.005 / 85 / 6 |
| Dağınık boyutlar | 109.261 | 103.634 | 3.009 / 1.083 / 4 |
| Önceki büyük iş yükü | 90.112 | 86.016 | 4.096 / 0 / 0 |
| Sürekli büyüme | 114.688 | 114.688 | 0 / 4.096 / 0 |
| Üçlü döngü | 24.576 | 24.576 | 0 / 4.096 / 0 |

Değişken bölgelerde oluşturma sayısı %19,10, birikimli tahsis baytı %18,05 azaldı. İki WARP örneğinde toplam 46 → 38 oluşturma ve %14,05 daha az birikimli tahsis ölçüldü. 345.307.392 bayt iki yöntemle de doğrulandı. Geçici tamponların en yüksek canlı alanı her iki yöntemde 32 MiB. Testin sabit 32 MiB geri okuma alanı bu sınıra ekleniyor. Buradan fiziksel VRAM veya takılma azalması çıkarılamaz.

## Tekrar ve denetim

[Son motor testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49883700369) Linux ve Windows’ta 127 Python denetiminden geçti. [Kısmi grafik iş akışı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49883279666) ayrıca 16 Python denetimi içeriyor. [Geniş ASD testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49883279572) ayrı okuyucunun kullanıldığı kodda eski araç kimliğini de doğruladı. Üç işin tamamı geçti. Geniş testin otomatik ürettiği sentetik CI dosyaları oyun yükleyicisi olarak dağıtılmadı. Sonraki kod değişikliği yalnız erken grafik önceliklendirmesi ve deney dosyalarına ait.

İlk iki engel kayıtlarda görülebilir. [İlk kurtarma deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49881935896) yedi benzersiz durumdan ayrı olarak beklenen sıralı sekiz isteği üretmedi. Yeni kod iki modu da kurtarılan baytlardan oluşturuyor. [Önceki tam test](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49881927772) okuyucu eski programa eklendiğinde değişen dosya kimliğini reddetti. İlk programa ve doğrulama başlığına yapılan değişiklikler geri alındı. Okuyucu artık yalnız araştırma iş akışında ayrı derleniyor. Kabul edilen dosya özetleri değişmedi.

Tekrarlamak için araştırma dalının ana dizininden Linux’ta çalıştırılabilen komutlar aşağıda. `--pinned-public` yalnız iki açık kaydın ve ilgili dört SHK dosyasının boyut ve SHA-256 denetimli kopyalarını okur. Üçüncü taraf oyun varlıkları bu depoya eklenmedi.

```bash
python3 -I -B -m unittest discover -s asd/engine -p 'test_*.py'
python3 -I -B -m unittest discover -s asd/pgp -p 'test_*.py'
python3 -I -B asd/engine/rogue_pair.py --pinned-public
python3 -I -B asd/engine/rogue_replay.py --pinned-public
python3 -I -B asd/engine/test_rogue_replay.py --pinned --pinned-public
g++ -std=c++20 -O2 -Wall -Wextra -Werror asd/engine/test_seed_window.cpp -o /tmp/seed-window
python3 -I -B asd/engine/seed_trial.py /tmp/seed-window --pinned-public
g++ -std=c++20 -O2 -Wall -Wextra -Werror asd/engine/test_transition_pool.cpp -o /tmp/transitions
/tmp/transitions
```

Arşiv taraması için [MOTOR-ARSIV.md](MOTOR-ARSIV.md) dosyasında belirtilen yerel girdi düzeniyle `python3 -I -B asd/engine/ue_resources.py GİRDİ_DİZİNİ` kullanılır. Yerel ASan/UBSan denemelerinde ortam kısıtı nedeniyle LeakSanitizer kapalıydı. GitHub’daki Ubuntu çalışmasında bu istisna kullanılmadı.

## Entegrasyon kararı

Aynı oyun sürümünden doğrulanmış program baytları, özgün bağlama sırası, sabit grafik durumları ve hedef kart uyumluluğu olmadan UE’ye ait adaylar yalnız inceleme amacıyla tutuluyor. Başka bir oyundan alınan imzalar kullanılmıyor. Bir sonraki karar için aynı sürümün bağımsız bir rotasında temel kare süreleriyle ilk kullanım ve tahsis zamanlarını birlikte ölçmek gerekiyor. Üretilen kare sayısı, bu kabul ölçümünün dışında tutulmalı.
