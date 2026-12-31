# R17 Neverball örnekleme tanısı

**R17'nin gerçek oynanıştaki Taa hatası ham girişten yüksek.** Aşağıdaki ilk satır eski karşılaştırmanın tam altı girdisini kullanır. Son satırda R17 yeni oyunda gerçekten çalıştı. Denetimler her satırda kendi X'i üzerinde hesaplandı. Yeni altı anın X özetlerinin hiçbiri eski kayıtlarla örtüşmedi. Farklı satırların canlı puanlarından model sıralaması çıkarılamaz.

| Oynanış kaynağı | X | F | S32 | G32 | R17 | O anda canlı ağ |
|---|---|---|---|---|---|---|
| Eski G32 | 0,006200 | 0,005937 | 0,031490 | 0,008281 | 0,030680 | 0,008281 |
| Eski E32 | 0,006339 | 0,006098 | 0,030862 | 0,008506 | 0,028805 | 0,008503 |
| Yeni R17 | 0,006768 | 0,006551 | 0,032234 | 0,008859 | 0,032808 | 0,032808 |

MAE, HUD öncesi doğrusal Rec.709 renk kanallarında hesaplanır. Her yöntemde sRGB8 giriş ve çıkış, iki kat çözünürlüklü hedefte doğrusal çözümleme sonrası 2×2 ortalama kullanılır. Her satırda easy ve fence, seviye başına üç farklı an ve eşit seviye ağırlığı vardır. İki seviye güven aralığına yetmez. Sayısal kanıt ayrıca sıfır, rastgele, klasik, A1, yeni alanda eğitilmiş renk, piksel, A1 tekrarı ve S32, N32, fresh, Q32, P32, E32 ve ara α değerlerini içerir. Dondurulan α=1, tam S32 ile aynı sonuçtur. Eşit etki iddiası yoktur.

## Kenar ve renk ayrımı

Eski G32 anlarında R17'nin X'e göre ek karesel hatasının %80,23'ü 4×4 blokların ortalamasında, kalanı blok içi değişimde. R17'nin bu iki bileşeni 0,0020368 ve 0,0014735. X için 0,0001090 ve 0,0009984. Blok ortalaması fiziksel ışığın nedeni veya doğruluğu hakkında tek başına bilgi vermez. Hedefte komşu piksel eğimi en az 0,10 iken aynı doğrultudaki eğimin yarının altına inme oranı X için %14,65, G32 canlı için %14,64, F için %10,22, S32 için %17,73, R17 için %25,52. İşaret ters dönüşleri bu sayımın içinde ve ayrıca kayıtlı. Bu ölçü geometri kayması ve yerel kontrastı birlikte yakalayabilir. Gerçek siluet kaybı sayısı olarak kullanılamaz.

Yeni altı anda canlı R17'nin aynı eğim kaybı %25,07 ve X'in %15,30. Yeni sette R17'nin ham girdiye göre ek karesel hatasının %78,24'ü blok ortalamasındadır. Taa daha sık örnekleme hedefidir. İyileştirilmiş fiziksel aydınlatma, malzeme ve Silver görünümünü doğrulamaz.

## Deney ve sınırlar

Yeni oturumlar ayrı kimlik doğrulamalı Xvfb ve Mesa llvmpipe kullandı. İlk korumalı çalıştırma yerel X11 soketi açamadı. Aynı komut yetkili yalıtılmış ortamda çalıştı. Her seviye 165 oynanış karesi ve 164 etkin kare içeriyor. Hiçbir etkin kare atlanmadı. Ölçülen altı anın tamamında RGB için X=D=B, T=U ve Z=P. Canlı Y ile bağımsız C++ CPU arasındaki en yüksek fark bir koddur. Orta yarıdaki en düşük görünür düzeltme 8.960 pikseldir. R17'nin kare karışım katsayısı altı yeni ve altı eski G32 anında 1. Sonuçlar hız, Windows, fiziksel GPU, masaüstü birleştiricisi veya fiziksel ekran kanıtı sunmaz.

İlk istemcide X ve D'nin alfası uyuşmadı. Tepe farkı 142 koddu. X/B, T/U, X/Y, Y/Z ve Z/P karşılaştırmalarında alfa farkı sıfır. `complete` alanı eski RGB geçerliliği içindir. Tam RGBA eşitliği olarak yorumlanamaz. İlk ölçümler korunmuştur.

## Yeniden çalışma

G2 kökünde hazır özel R17 kurulumu ve SDK ile çalıştırılır. İlk yakalama her seviye için farklı bir yerel dizin adı basar. İkinci komutta o iki dizin seçilir. Eski eşli kayıtlar yerel `.work/s32/target-*` içinde yoksa doğrulama durur. Yalnız kanıt testleri için ham kayıtlar gerekmiyor. Yeni sonuç dosyası adı zorunludur.

```sh
export PYTHONPATH="$PWD/s32/next:$PWD/s32:$PWD" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
P=../.work/fresh/bin/python3
D=s32/next/taa
"$P" -m unittest discover -s "$D/tests" -v
"$P" "$D/capture.py" easy fence
"$P" "$D/route6.py" --easy "$EASY" --fence "$FENCE" --out .work/taa-new.json
```

İkinci, bağımsız istemci yalnız alfa deneyi içindir. Yeni, boş `.work/lumen/taa/work/alpha` yolu gerekir. Derleyici, yazılabilir kaynak kopyası ve çıktılar bu dizini kullanır. SDK ve R17 model dosyası salt okunur.

```sh
"$P" "$D/alpha_probe.py" build
"$P" "$D/alpha_probe.py" easy fence
"$P" "$D/inspect_alpha.py" easy fence --out .work/taa-alpha-new.json
```

## Alfa ayrışmasının kaynağı ve denetimi

İlk kurulum değiştirilmeden yeni bir araştırma ikilisi derlendi. Aynı oyun anında eski yönteme göre RGBA8 ile V, ardından varsayılan tampondaki alfa bit sayısı sıfırsa RGB8 ile D yeniden çizildi. Alfa biti varsa ilk biçim korunuyor. Yeniden çizim X'i girdi olarak kullanmıyor. Yüksek örnekleme T ve U biçimi RGBA8 olarak kaldı. Oyun köprüsüne V çağrısı ve ölçüm kaydı eklendi. Model, asıl filtre ve ağırlıklar aynı kaldı. İlk çalıştırma denemesi SDK kilidinde süre aşımına uğradı. İkinci deneme kilit alındıktan sonra başladı.

Ayrı istemcide easy ve fence için toplam 330 oynanış karesi, 328 etkin kare ve altı doğrulama anı var. Varsayılan tampon 0, V 8, D 0, T ve U 8 alfa biti bildirdi. Bütün anlarda X/V RGB farkı sıfır iken alfa tepe farkları 122–134 koddu. X ve D'nin tam RGBA özetleri birebir aynı çıktı. X/B, T/U ve Z/P tam RGBA özetleri de eşleşti. Böylece farklı alfa depolamanın bu ortamda gözlenen ayrışmayı açıklayabildiği görüldü. C++ CPU karşılaştırmasında en yüksek fark bir kod, merkezde en az 8.956 piksel değişimi ölçüldü.

Bu değişiklik yalnız ayrı tanı istemcisinde sınandı. Kurulu ilk istemcinin alfa kusuru sürüyor. Sınanan pencere biçimi dışında alfa bitlerinin farklı olduğu bir platforma genellenemez. Sonuçlar `evidence/alpha.json` altında, ilk istemcinin değişmemiş ölçümleri `evidence/taa.json` altındadır.
