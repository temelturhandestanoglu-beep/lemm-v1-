# AYAR-01 · Sade gücü, sayı biçimi değişince varsayılana dönebiliyor

**P2, tek kök, 2.1.21'den devralındı.** Oyun sürecindeki ondalık ayıracı ve C++ sayı okuyucusu uyuşmadığında kaydedilen 1,25 veya 2,60 gücü yeniden açıldığında 2,00 oldu. Bu sonuç paylaşılan C/C++ kitaplıklarıyla çalışan ürün kodu sınamasına aittir. Windows'un ekran dilinin Türkçe olması tek başına bu koşulu göstermez.

## Kullanıcı yolu

[Kurulum rehberinin](../../../lemmylevni/OKU.md) 75. satırında kaydedilen gücün hatırlanması beklenir. Satır 89 bağımsız güçlerin korunacağı örneği verir. INSERT → NR → Sade → güç → Ayarları kaydet yolunda bu zincir çalışır.

* [DlssNr_Menu.cpp](../../../OptiScaler/dlssnr/DlssNr_Menu.cpp#L643) 643–647 → [Config.h](../../../OptiScaler/Config.h#L527) 527–534 gücü düzenler. Karşılaştırmada 2.1.21 için eski doğrudan değer ataması kullanılır.
* [menu_common.cpp](../../../OptiScaler/menu/menu_common.cpp#L12449) ayarları kaydeder. [Config.cpp](../../../OptiScaler/Config.cpp#L1426) 1426–1431 ve 2144–2163 sayıları `std::to_string` ile yazar. SimpleIni diske kaydı satır 2760'ta yapar.
* Yeniden açılışta Config.cpp 184–191, 757–773 ve 2950–2959 → [isFloat](../../../OptiScaler/Config.cpp#L44) 44–47, geçerli C++ yereline bağlı `std::istringstream` kullanır. Sayının tamamını okuyamadığında anahtar yok sayılır.
* [MochizukiRenoKeys.inc](../../../OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc#L186) varsayılanı 2,00. [MochizukiBackend.cpp](../../../OptiScaler/dlssnr/backend/MochizukiBackend.cpp#L151) 151–159 bu değeri kontrol yapısına iletir. Doğrudan `reno_fast_strength` alanındaki fark ölçüldü. Görüntü kalitesi ölçülmedi.
* Önceki sürümün [Config.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/9532cdcd5d791e10b106ff6b1c886a3a044bd35a/OptiScaler/Config.cpp#L41) dosyasında aynı okuyucu 41, yazıcı 1384 ve okuma 2885. Yeni iki güç anahtarı aynı okuyucuya bağlı.

## Tekrar

[locale_round222.py](../../../tests/lemmylevni2/locale_round222.py) testinin yolu değişmeden, her sabit kaynağın kökünde aşağıdaki komutla o sürümün `tests/lemmylevni2/profile218.py` kaynağı yeniden kullanılır. Testi dışarıdan çağırmak için betiğin mutlak yolu da verilebilir.

```sh
locale -a | grep -E '^(en_US|tr_TR)\.utf8$'
python3 -IB tests/lemmylevni2/locale_round222.py
```

Debian/Ubuntu üzerinde yerel tanımları eksikse ve `locales` paketi kurulmuşsa `sudo locale-gen en_US.UTF-8 tr_TR.UTF-8` ile oluşturulabilir. Ölçüm yapılan ortamda ikisi de hazırdı. Windows'ta x64 MSVC Developer Command Prompt içinde `python -IB tests\lemmylevni2\locale_round222.py` aynı testi `/MD /O2 /fp:fast /std:c++latest` ile derler. Derleme hatası veya yerelin yüklenememesi ürün kaybı sayılmaz. Sekiz RESULT satırı ve nihai sayaç aranır.

Test bir ana süreç programı ve ortak çalışma zamanı kullanan bir kitaplık derler. Ana program yereli seçer. Kitaplık iki ondalık ayıracını bağımsız denetler. Özgün Config yükleme/kaydetme parçalarını, SimpleIni'yi, geçiş seçimini ve ağ denetim alanlarının doldurulmasını çağırır. ImGui düğmelerine fiziksel tıklama, yayımlanan DLL ile çalışan oyun veya Windows ayar ekranı bu sınamanın kapsamında değildir.

## Linux karşılaştırması

G++ 14.2.0, glibc 2.41, Python 3.12.14. Her sürüm için 8 düzen × 3 bağımsız tur. Her turda bir yazıcı ve yeni bir okuyucu süreç çalışır. Her ikisi de 1,25, 2,00 ve 2,60 değerlerini sınar. C-tr yalnız `setlocale(LC_NUMERIC, "tr_TR.utf8")` kullanır. CPP-tr `std::locale::global` ile C++ ve C yerelini birlikte değiştirir. en denetiminde de aynı ayrım kullanıldı.

| Yazıcı → okuyucu | 2.1.21 hatalı yeniden açılış | 2.1.22 hatalı yeniden açılış |
|---|---:|---:|
| C → C | 0/3 | 0/3 |
| C-en → C-en | 0/3 | 0/3 |
| CPP-en → CPP-en | 0/3 | 0/3 |
| C-tr → C-tr | 3/3 | 3/3 |
| CPP-tr → CPP-tr | 0/3 | 0/3 |
| C → CPP-tr | 3/3 | 3/3 |
| CPP-tr → C | 3/3 | 3/3 |
| C → C-tr | 0/3 | 0/3 |

Her iki sürümde ayrı ayrı 24 yeniden açılışın 9'unda 72 değer karşılaştırmasının 18'i başarısız oldu. Varsayılan 2,00 aynı kaldığı için o değerde görünür kayıp sayılmadı. İki sürüm de kod 1 döndürdü.

```text
write host=C-tr C=tr_TR.utf8 CPP=C
PASS Sade=1.25 INI=1,250000 ABI=1.25
PASS Sade=2 INI=2,000000 ABI=2
PASS Sade=2.6 INI=2,600000 ABI=2.6
read host=C-tr C=tr_TR.utf8 CPP=C
FAIL Sade=1.25 INI=1,250000 ABI=2
PASS Sade=2 INI=2,000000 ABI=2
FAIL Sade=2.6 INI=2,600000 ABI=2
RESULT C-tr -> C-tr [1, 1, 1]
failed reopens 9 of 24
```

## Erişilebilirlik ve sınır

Özgün ZIP içindeki OptiScaler.dll 35.455.488 bayt, SHA-256 `55b94fa4fd2169576a98a8f333426c404673ed09457b869e372a6688e8a0511b`. PE içe aktarımlarında MSVCP140.dll, `_Getgloballocale`, VCRUNTIME140.dll, api-ms-win-crt-stdio ve api-ms-win-crt-locale görülüyor. Ürün bu çalışma zamanlarını aynı süreçte paylaşabilir. Tarama sırasında çekirdekte sayısal yereli sabitleyen `setlocale`, `_configthreadlocale`, `std::locale::global` veya Win32 iş parçacığı yerel değişimi bulunmadı. Ayrı MochizukiNrRuntime.cpp 195 yalnız LC_CTYPE ayarlıyor. Belirli bir oyunun bu yerel değişimini yaptığına dair veri yok. G++ sonuçlarıyla dağıtılan Windows dosyasındaki kayıp oranı hesaplanamaz.

Öneri, yalnız sayı yazma ve okuma yolunu yerelden bağımsız hale getirmek ve eski virgüllü değerleri de okumak. Sürecin genel dilini değiştirmeden iki sürümün geçerli kayıtlarını ve bağımsız Sade/Ekstrapolasyon değerlerini sınamak gerekir.

## Windows teyidi ve karar

Aynı koşullar Windows Server 2022 ve x64 MSVC üzerinde de ayrı işlerde çalıştırıldı. [2.1.22](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568168012/job/162652884715) ve [2.1.21](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568168012/job/162652884308) için aynı 9/24 açılışta 18/72 değer bozuldu. Her üç sorunlu grupta 3/3, beş kontrol grubunda 0/3. 2,00 kaydı varsayılanla aynı olduğundan değer farkı gözlenmedi. [Kırmızı test](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d5e72d09) iki işte de 1 döndürdü. Başarısızlık sayıları kullanıcı yaygınlığı tahmini değildir. Ürün düzeltmesi yok. N’ye bir P2 eklendi.
