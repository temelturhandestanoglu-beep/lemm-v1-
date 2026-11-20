# Görev 1 · Kurucuda etkin model seçimi

Kurucudaki Prepare ve bileşen yenileme işlevleri iki INI, seçili modelin gerçek dosya yolu ve doğrulanmış dosya kimliğine göre karar veriyor. İncelenen dondurulmuş 2.0 kurucu son 40 vakanın 17'sini, yama uygulanmış kurucu 40'ını geçiyor. İlk çalıştırılan, üretim kodu değişmeden yazılan 37 vakalık RED ise 16/37 idi. İki paket varsayılanı, önce eksik `dlssnr-small.bin` ile reddedilirken şimdi Small olmadan Classic'i doğruluyor.

## Uygulama

- `packaging/v20/installer-model-selection.ps1` iki INI'yi ortak bir işlevle değerlendiriyor. INT4+ACO ve açık Original seçimi öncelikli. Diğer durumlarda doğru konumdaki Network INI'si okunur. Old seçimi veya eksik anahtar, çalışma zamanının çözümlediği Classic normal dosyası yoksa Small'a düşer. Bilinmeyen/açık boş değer, deneysel model ve açık Small için Small gerekir. Optimized ve diğer tercihlerin değeri korunur. Ağ okuyucusu UTF-8/BOM, iki yorum işareti, yinelenen anahtarlar, ASCII anahtar karşılaştırmaları ve çalışma zamanındaki 16 MiB sınırını izler.
- `packaging/v20/installer-model-aliases.ps1` ve kendi patch spec'i fiziksel Classic varlığını, boyut ve hash doğrulamasından bağımsız olarak sorabilmeyi sağlıyor. Normal alias keşfi eski dosya önceliğini, iki onaylı alias boyutunu ve SHA kontrollerini koruyor.
- `packaging/v20/installer-model-selection.patch.json` doğrulanmış keşif sonrasında gereksinimleri hesaplatıyor, açık/kayıtlı kaynaktan çıkarımdan sonra yeniliyor ve son kararı hazırlanan dosyalardan alıyor. Bu sayede çıkarımla Classic geldiğinde yanlış Small gereksinimi otomatik kaynağa başvurmuyor. Son kontrol gerçek stage'deki Classic'i görüyor. Harici model klasöründe kalan, doğrulanmadığı için oyun klasörüne kopyalanmayan bozuk Classic, kullanılabilir Small'u gereksiz yere engellemiyor. Buna karşılık stage'de kalan bozuk Classic/CC dosyası varken doğrulanmış Small ile hazır sonucu verilmiyor.
- Aynı spec içindeki `L11-RefreshAssets` değişikliği her INI ve model dizini için stage/game kökünü bağımsız belirliyor. x86 için `OptiScaler64` uygulanıyor. Seçili dosyanın legacy/CC adı, varlığı, alias boyutu, kayıtlı boyut/kimlik ve ürün model pini denetleniyor. Yenilenmiş makbuz önceki `available` değerinin her iki yönünde de güncellenebiliyor.
- `packaging/v20/build.py` iki hedefin taban ve sonuç kimlikleri ile tek seçim helper'ını ilk yazmadan önce doğruluyor. Paket kanıtına spec'i, BUILD-INFO/payload'a kaynak, yama ve etiketleme sonrası kimlikleri ekliyor. `verify_package` paketlenmiş iki hedefi, helper ve spec'i denetliyor. Eski alias kaydında `patched_sha256` yeni seçimin girdi kimliğidir; paketlenmiş son `assets.ps1` kimliği `installer_model_selection.targets` altında kayıtlıdır.
- `packaging/v20/test_model_selection.py` ve `tests/model-selection.Tests.ps1` gerçek Prepare, Refresh, profil, filesystem, dosya kimliği, makbuz ve çıkarım/dönüştürme çağırıcılarını çalıştırıyor. `test_model_aliases.py` iki aşamalı üretim yamasını kullanıyor ve Small testleri için açık Network tercihi yazıyor. `test_builder.py` iki hedef ön kontrolü, tarihsel/güncel kimlikler ve dört ayrı paket öğesinde değiştirilmiş baytların reddini sınıyor.
- Yeni byte-pinned girdiler `packaging/v20/tests/fixtures/base164-components.ps1`, `opennr/OptiScaler.ini` ve `opennr/dlssnr-amd.ini`. Kaynak `../v2-package-inputs/base164/Lemmylevni-1.6.4`. İki INI'nin dondurulmuş 2.0 paketindeki karşılıkları aynı SHA'ya sahip. Yerel fixture `.gitattributes` karışık CRLF/LF dahil bu baytları korur. Önceden mevcut `base164-assets.ps1` ve tarihsel overlay dosyaları değiştirilmedi.

## Komutlar ve ölçümler

Çalışma dizini `/workspace/scratch/6421d6e9d4e7/lemmylevni-model-default`. Aşağıdaki kısaltmalar shell'de atanabilir.

```sh
evidence=.superpowers/sdd/model-selection-20261120
ps=../build-tools/pwsh-7.4.6/pwsh
frozen=../native-clear-validation/internal-package/installer/h024
```

| Çalıştırılan komut | Çıkış | Ölçüm |
|---|---:|---|
| `python packaging/v20/test_model_selection.py --pwsh "$ps" --out "$evidence/installer-red"` | 1 | Üretim değişikliği öncesi 16/37 geçti, iki paket varsayılanı da `H024.MochiUnavailable` ve eksik Small üretti. |
| `python packaging/v20/test_builder.py` | 1 | İlk 11 sözleşme testinin 10'u geçti. Yeni builder API'si henüz mevcut değildi. Ayrı davranış RED'i yukarıdadır. |
| `python packaging/v20/test_model_selection.py --pwsh "$ps" --out "$evidence/installer-green"` | 0 | İlk 37/37 GREEN. |
| `python packaging/v20/test_model_aliases.py --pwsh "$ps" --out "$evidence/alias-green"` | 0 | İlk 16/16 alias doğrulaması. |
| `python packaging/v20/test_builder.py` | 0 | İlk 11/11 builder doğrulaması. |
| `python -B packaging/v20/test_model_selection.py --pwsh "$ps" --scripts "$frozen" --out "$evidence/installer-frozen-red"` | 1 | Nihai 40 beklenti, değişmemiş dondurulmuş 2.0 işlevleri: 17/40 geçti, 23 davranış farkı. |
| `python -B packaging/v20/test_model_selection.py --pwsh "$ps" --out "$evidence/installer-delivery-green"` | 0 | Yama uygulanmış nihai betikler, 25 Prepare ve 15 Refresh: **40/40**. |
| `python -B packaging/v20/test_model_aliases.py --pwsh "$ps" --out "$evidence/alias-final"` | 0 | **16/16**, aynı nihai assets.ps1 ile. |
| `python -B packaging/v20/test_builder.py` | 0 | **11/11**, paket spec/helper ve iki hedefin ayrı ayrı kurcalanması dahil. |
| `git diff --check -- packaging/v20` | 0 | İzlenen dosyalardaki değişikliklerde whitespace hatası yok. |

Komut stdout/stderr kayıtları `$evidence/<ad>.log`; Python koşucularının tam beklenti, gözlem ve vaka kayıtları `$evidence/<ad>/results.json`. Builder kayıtları `builder-red.log`, `builder-green.log`, `builder-final.log`. Ek Unicode RED'inde iki gerçek Prepare çalıştırması, değeri başında NBSP bulunan `old` ve içinde soft hyphen bulunan `old` için yanlış Classic-hazır sonucunu üretti; iki PowerShell işlemi 0, gözlem kontrolü 1 çıktı. Ham çıktılar `$evidence/unicode-red/*.json`. Son pakette her ikisi de doğrulanmış Small gerektiriyor. Nihai 40 vakanın daha önceki özdeş betik koşusu `$evidence/installer-final/results.json` içindedir.

## Vaka kapsamı ve kimlikler

| Girdi | Gözlenen son davranış |
|---|---|
| Gerçek paket INI'leri, NR profili, legacy Classic veya boyutu doğru CC alias, hazır INT4, Small yok | İki kurulum hazırlığı da başarılı. Seçim Classic, Optimized=1; OriginalModel=false kaldı. |
| Absent dosya/anahtar, Old/Original/310.8, BOM, iki yorum işareti, çift Model, farklı bölüm | Son geçerli Network Model dikkate alındı. Classic dosyası yoksa doğrulanmış Small ile başarılı. |
| Açık Small, Experimental, bilinmeyen ve boş değer, Unicode boşluk/görünmez karakter | Classic mevcut olsa da eksik Small belirleniyor. |
| Açık Original, ACO+INT4, ACO kapalı INT4 | Zorunlu Classic veya Classic+INT4 uygulanıyor. ACO kapalıyken Network tercihi geçerli. |
| Başarısız isteğe bağlı INT4 üretimi | Classic FP8 hazır kalıyor; zorunlu INT4 aynı başarısızlıkta reddediliyor. |
| Harici bozuk legacy + geçerli CC alias, stage'de kalan bozuk legacy/yanlış boyutlu alias, makbuzsuz Classic, yanlış pin | Harici bozuk kaynak kopyalanmıyor. Runtime'da seçilecek doğrulanmamış Classic hazır sayılmıyor. |
| Açık, kayıtlı veya otomatik kaynaktan yalnız Classic çıkması | Son doğrulama yeni Classic'i görüyor. Kayıtlı kaynak başarıyla Classic sağladığında hatalı otomatik kaynak gerekmiyor. |
| Ayrı staged/live INI'ler, değişen model kökü, x86 runtime kökü, CC alias kayıtları | Prepare/Refresh ilgili fiziksel kökü ve alias'yı kullanıyor. Karşıt klasöre yazılan yanıltıcı fixture seçimleri sonuca karışmıyor. |

Tüm nihai vakalarda PowerShell süreci 0 çıktı. Her vaka hazır/hata sonucunu bağımsız sabitle karşılaştırdı, iki INI dosyasının baytlarını ve oyun dizinindeki dosya baytlarını işlem öncesi/sonrası doğruladı. İki paket varsayılanı için gerçek aktivasyonun zorunlu olarak değiştirdiği OptiScaler.ini için karşılaştırma, aktivasyon sonrasından Prepare sonrasına yapıldı.

| Hedef | Yama giriş SHA256 | Yama çıkış SHA256 | Paket etiketlemesi sonrası SHA256 |
|---|---|---|---|
| assets.ps1 | `a23a3f044cf0ca45c0e7de95efecd48d0f8f85506e9c89279a1c72d788b465e5` | `bcf3853597de598c0ba32532fa7fb1c339ecc25f8922fabef4d0eaa316303149` | `bcf3853597de598c0ba32532fa7fb1c339ecc25f8922fabef4d0eaa316303149` |
| components.ps1 | `75f52b01fbf30fec6b5be93531061d66fb7b3a0c3955ffb0fb9280fa1a00da36` | `7cba5ac0e11d61f71d9e9da72b73adcde69fa4dc2182dc0b27af9beb19e971b1` | `57c6c90383c982c3df2a6a055e442bdc8f83dfdb8bd7c0ce1092d11912b4ee23` |

Seçim helper SHA256 `a1f155339e6ad2edaac605d9b58056690b3933e0a4a18d8d2c061bd693ddf044`, seçim patch spec SHA256 `e48ef2bd2bd748c1e4a12a49f7066647e8161bdc5272285fecb351f8163c675c`. Önceden var olan dış `DEFAULT-SELECTION-RED.json` SHA256 `ecbde4e45e3445d1f8af1293d7a65d389ce5f4cbb0780029e97207c2ce2f60bb`.

## Sınırlar

Çalışma POSIX üzerinde PowerShell 7.4.6 ile yapıldı. Sentinellerin hesaplanan gerçek SHA'ları, yalnız oturuma ait geçici dizinde bilinen model pinlerine eşlendi. CC alias örneklerinde ürünün gerçek boyutları kullanıldı. Çıkarım ve dönüştürme vakaları gerçek PowerShell çağrı, dönüş kodu ve doğrulama yolunu kullandı; çağrılan iki yerel süreç kontrollü POSIX test araçlarıydı. Kaynak/oyun dosyalarının ve INI'lerin bütünlüğü gerçek dosya sistemi üzerinde kontrol edildi. Değişen kurucu gövdeleri byte-pinned'dir; çevredeki tarihsel profil/metadata yardımcıları kaynak depo fixture'larından yüklenmiştir.

Özel model, Daniel host, gerçek Windows dönüştürücü, tüm kurucu işlemi, shader/GPU/oyun, başlangıç ve sürüm kararlılığı bu işin ölçüm kapsamı dışındadır. Dondurulmuş paket yalnız okundu. Ürün arşivi, uzak yazma, commit veya indexleme yapılmadı. İş akışı entegrasyonu, kaynak dondurma ve teslim paketiyle kapsamlı kabul denetimi kontrolörün işidir.

## Bağımsız inceleme düzeltmesi 1 · OptiScaler bayraklarının gerçek değerleri

İlk turdaki 40/40 sonucu, üç OptiScaler bayrağı için katı boolean semantiğini kapsamıyordu. İnceleme bulgusu doğrulandı. Önceki helper, `Int4=true` ve `Aco=auto` ile yalnız Small varken hatalı hazır sonucu verdi. `OriginalModel=1` için aynı geçerli Small'u hatalı biçimde reddetti. Her iki kusur da hem gerçek Prepare hem de gerçek Refresh gövdesinde ek testlerle tekrar üretildi.

**Çalışma zamanı karşılaştırması.** `flags-oracle/characterize.py` depodaki `Config.cpp` dosyasından `Config::readString` ve `Config::readBool` gövdelerini doğrudan alıp deponun `external/simpleini/SimpleIni.h` dosyası ve varsayılan `CSimpleIniA` ile derledi. Üretim Config'inin diğer Windows bağımlılıkları kullanılmadı. 15 farklı disk INI'si, gerçek iki C++ okuma gövdesinden geçirildi. Testte elle yazılan 15 gereksinimin tamamı bu gözlemler ve Config.h varsayılanları ile uyuştu. Tam ham `true`, `false` ve `unset` gözlemleri `flags-oracle/results.json` dosyasındadır.

Örnek olarak `Int4=true ; comment` tanımsız INT4 verir. `Int4=true` yanında `Aco=false # comment` yazıldığında ACO tanımsızdır. Tanımsız ACO açık, tanımsız INT4/Original kapalı olur. `1`, `yes`, `on`, tırnak içindeki `"true"`, boş, bilinmeyen, Unicode boşlukla başlayan ve `auto` değerleri de tanımsızdır. Büyük/küçük harf değişebiliyor. Boşluk/tab değer sınırından kırpılıyor. Son yinelenen kayıt öncekinin yerini alıyor ve ilk NUL'dan sonraki içerik okunmuyor. Sadece Network dosyasının kendi okuyucusu satır içi yorumları kesiyor.

**Değiştirilen üç dosya.** `installer-model-selection.ps1` içindeki ortak `Get-L20OptiMochiFlags` üç alanı bir defada okuyup alanın gerçek varsayılanıyla değerlendiriyor. Aynı `Get-L20MochiRequirements` her iki kurucu çağırıcısı tarafından kullanılıyor. `installer-model-selection.patch.json` yeni helper kimliğini taşıyor. `test_model_selection.py` şimdi 15 OptiScaler metnini hem Prepare hem de Refresh üzerinden çalıştırıyor. İki model zorunluysa Prepare'nin hata mesajında her iki eksik ad da aranıyor. Yalnız geçerli Small bulunan fallback fixture'larında hem yanlış kabul hem yanlış ret görünür. Yeni spec SHA256 `5fc0f0fc20b30b9ab6081224a1f7ba7cd5d1c3a28f77f792d8863b2b70253d37`, yeni helper SHA256 `0cc167f5afe7f91984292da8068e6e8e255dc14adc9daa4eafce776546773806`. Assets/components hedef dosyalarının üstteki SHA'ları aynı kaldı. Kayıt doğrulamasında yeni helper ve spec hash'leri kullanıldı.

Aşağıdaki ölçümler birinci turun sonuçlarından ayrıdır. `$ps` ve `$evidence` yukarıdaki yolları gösterir. `$previous` değeri `$evidence/installer-delivery-green/scripts/installer/h024` olarak alındı. `$previous` önceki gerçek yama uygulanmış installer betikleridir.

| Komut | Çıkış | Ölçüm |
|---|---:|---|
| `python -B "$evidence/flags-oracle/characterize.py"` | 0 | g++ 14.2, C++20, gerçek SimpleIni ve Config okuyucuları, 15/15 giriş gözlendi. |
| `python -B packaging/v20/test_model_selection.py --pwsh "$ps" --scripts "$previous" --out "$evidence/flags-red"` | 1 | Üretim düzeltmesinden önce ilk 14 yeni girdi ile 48/68; 20 kurucu/makbuz hatası. |
| `python -B packaging/v20/test_model_selection.py --pwsh "$ps" --out "$evidence/flags-green"` | 0 | Aynı 68 davranış düzeltme sonrası 68/68. |
| `python -B packaging/v20/test_model_selection.py --pwsh "$ps" --scripts "$previous" --out "$evidence/flags-final-red"` | 1 | Tüm 15 girdi ve önceki 40 vaka ile 50/70; 20 RED. |
| `python -B packaging/v20/test_model_selection.py --pwsh "$ps" --out "$evidence/flags-final-green"` | 0 | Tüm 40 Prepare ve 30 Refresh vakasında **70/70**. |
| `python -B packaging/v20/test_model_aliases.py --pwsh "$ps" --out "$evidence/flags-alias"` | 0 | **16/16**. |
| `python -B packaging/v20/test_builder.py` | 0 | **11/11**, paketleme/yama doğrulaması. Log `$evidence/flags-builder.log`. |

Tüm PowerShell koşularının konsol çıktıları ve beklenen/gözlenen sonuçlar yukarıdaki `--out` dizinlerinde, koşucu özetleri aynı adlı `.log` dosyalarındadır. Gerçek GPU, özel model, tam Windows kurucu veya paketleme matrisi çalıştırılmadı. İnceleme sonrası kaynak revizyonu için son kabul ayrı bir kontrolör kapısıdır.
