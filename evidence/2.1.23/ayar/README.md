# AYAR-01 · Sade ve Ekstrapolasyon gücü

**GEÇTİ** · Debian 13, x86-64, glibc 2.41, GCC 14.2.0 ve Python 3.12.14. SimpleIni `6048871ea9ee0ec24be5bd099d161a10567d7dc2`. Bu sınav ürünün C++ ayar kodunu, gerçek INI serileştirmesini, yöntem seçimini ve ağ denetim alanlarını çalıştırır. Windows DLL’si, fiziksel INSERT girişi, gerçek ağ, GPU ve oyun görüntüsü bu ölçümün dışındadır.

| Derlenen kaynak | Hatalı açılış | Hatalı değer | Sonuç |
|---|---:|---:|---|
| [2.1.21](red21.txt) · `9532cdcd5d791e10b106ff6b1c886a3a044bd35a` | 9/24 | 18/72 | KALDI |
| [2.1.22](red22.txt) · `63312fbb6eed0e4ce8f803119dc171c88f5ac9be` | 9/24 | 18/72 | KALDI |
| [Düzeltme](locale_round222.txt) · `220dcbfa9a6f9dc2db7a733a99154d78ba81c18c` | 0/24 | 0/72 | GEÇTİ |

[Ölçüm kimlikleri](audit.json) her kaynak için özgün derleyici girdilerini, test uygulamasını, paylaşılan kitaplığı ve günlüğü SHA-256 ile bağlar. Denetimin [locale_round222.py](../../../tests/lemmylevni2/locale_round222.py) dosyası `0b1cff3282a45e0f8f90eabc622eccd6994e4260` kaydından aynen alındı. Her sürümün kendi `profile218.py` testi kullanıldı. Adayın üç ürün dosyası ve üç test kaynağı kayıtla bayt bayt karşılaştırıldı. Kaynak, uygulama veya kitaplık derlemesi farklıysa eski ölçüm taşınmamalı.

## Nasıl oluşuyor?

Aynı süreçte C ondalık ayıracı virgül, C++ ayıracı nokta olduğunda `std::to_string` örneğin `1,250000` yazıyordu. `Config::readFloat` içinden çağrılan `isFloat`, akışta sayının sonuna ulaşamadığından anahtar okunmamış sayılıyor, `MochizukiRenoKeys.inc` içindeki 2,00 varsayılanı `reno_fast_strength` alanına gidiyordu. Sekiz yapılandırmada üçer bağımsız yazıcı ve yeni okuyucu süreci çalıştı. C-tr → C-tr, C → CPP-tr ve CPP-tr → C çiftlerinde hem 1,25 hem 2,60 her turda kayboldu. Aynı dil ayarlarında iki taraf da virgül kullanınca kayıp olmadı. 2,00 kaybı saklayabilen negatif kontroldür. Bu sayılar oyunlardaki görülme sıklığını göstermez.

[Config.cpp](../../../OptiScaler/Config.cpp) yalnız `DlssNr` bölümündeki `MochizukiRenoFastStrength`, `MochizukiRenoSadeStrength` ve `MochizukiRenoExtrapolationStrength` için [PassStrengthIni.h](../../../OptiScaler/PassStrengthIni.h) kullanır. Eski virgüllü ve noktalı sayılar yerelden bağımsız okunur. Yeni seçimler, aynı float değerine tam dönen noktalı veya tamsayı biçiminde kaydedilir. Diğer ayarların sayısal okuyucuları ve varsayılanları korunur. Uygulama C veya C++ yerelini değiştirmez. Tek bir virgül veya nokta, bu anahtarların 1–3 aralığında ondalık işaretidir. Örneğin `1,234` ve `1.234` aynı kesirdir. 1234 geçerli bir güç olamaz. Karışık ve yinelenen ayraç, boşlukla gruplama, son ek, NaN ve sonsuzluk reddedilir. Sonlu sınır dışı değerlerde önceki 1–3 sınırlaması korunur.

[Config.h](../../../OptiScaler/Config.h) yüklenmiş üç tercihi birlikte tutar. Bu sayede yalnız başka bir ayar kaydedildiğinde eski tek taraflı profil tamamlanmaz, virgül veya açık varsayılan değer silinmez. Gerçek düzenlemede iki güç ayrı tutulur. “Ortak güce dön” seçimi bağımsız anahtarları kaldırır. Diğer yöntem ve ortak güç kaybolmadan etkin tercihin ağ alanları `reno_fast_sade`, `reno_fast_method`, `reno_fast_strength` ve Ekstrapolasyon için `reno_fast_passes_0` üzerinden sınandı.

## Ek sınamalar

[Önce](extended-red.txt) · [Sonra](extended-green.txt) · [Ek test](../../../tests/lab222/locale223.py)

Yazılım sınırları her karşılaştırmada tam eşitlik ve sıfır beklenmeyen değişimdir. Linux üzerinde `locale -a` içindeki 191 adın tamamı, POSIX ile C gibi eş adlar dahil, yazıcı ve okuyucu olarak eşlendi. İki son seçimle 72.962 yeniden yükleme aynı süreçte, ayrı Config nesneleri ve SimpleIni verisiyle koştu. ASan, UBSan ve `-ffast-math` açık. 2.674 geçerli veya sınırda eski değer, 9.168 geçersiz ya da otomatik değer, 1.528 tek taraflı profil ve 1.337 düzenleme denendi. Bu sıra deterministiktir, rastgele tohum ve kare aralığı yoktur. Test düzeneğinde POSIX adı C olarak dönebildiğinden dil değişimi karşılaştırması standart kitaplığın verdiği etkin adla yapıldı.

[Profiller](profile218.txt) · [Menü ve disk](menu_round222.txt) · [INI ve alan geçişleri](case218.txt) · [Önceki sürüme geri dönüş](profile_rollback216.txt)

## Tekrar

Aday kökünde mutlak test yolunu ayarlayın. İki eski üründe de aynı `locale_round222.py` dışarıdan çağrılabilir. Her kaynak için kendi `external/simpleini` alt modülü hazır olmalıdır. Özgün denetimde eski kaynakların beklenen çıkış kodu 1, yeni kodun 0. Eksik yerel, derleme hatası veya sekiz RESULT satırının tamamlanmaması ürün sonucu sayılmaz.

```sh
LAB="$PWD/tests"
python3 -IB "$LAB/lemmylevni2/locale_round222.py"
python3 -IB "$LAB/lab222/locale223.py" --all
for test in profile218 menu_round222 case218; do
    python3 -B "$LAB/lemmylevni2/$test.py"
done
legacy="$(mktemp -d)"
git archive 263491d175b034449427062ef6c476620940c03a OptiScaler/Config.h OptiScaler/Config.cpp | tar -xf - -C "$legacy"
python3 -B "$LAB/lemmylevni2/profile_rollback216.py" --legacy-config "$legacy/OptiScaler"
```

Hızlı kontrol için `--all` kaldırıldığında C, tr-TR, en-US, de-DE ve fr-FR kullanılır. Her iki yerel testi de x64 MSVC ortamında çalıştırılabilir. Yeni kodun Windows doğrulaması bu yerel raporda **ÖLÇÜLMEDİ**.
