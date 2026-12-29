# Tekrar denetimi, negatif kontroller ve kurulum

## Komutlar ve örnek sayısı

[Çalıştırma ve önkoşullar](../../../docs/DENETIM.md). Linux x86-64, Python 3.12.14, g++ 14.2.0, SimpleIni `6048871ea9ee0ec24be5bd099d161a10567d7dc2`, Vulkan-Headers `69adb3b9f65bd88e3b1794dc04dd3a9de660f13b`. `LEMMYLEVNI_VULKAN_HEADERS` son kaydın include klasörü. Başlangıçta kısıtlı kabuğun ptrace katmanında LeakSanitizer çalışamadı. Ardından başlık yolu eksik olduğu için reuse217 derlemesi ve ona bağlı kapı kaldı. Bu eksik çalışmalar başarı sayılmadı. Gerekli bağımlılıklar tamamlanıp ptrace dışında yeni geçici dizinde, araçlar ve kabul sınırları değiştirilmeden, üç komutun çıktısı ayrı saklandı.

```sh
D="$(mktemp -d)"
python3 -IB tools/denetim.py hizli --out "$D/hizli"
python3 -IB tools/denetim.py kapsamli --ek 3 --out "$D/tam"
python3 -IB tests/lemmylevni2/denetim_kapi.py "$D/tam"
```

| Sürüm ve komut | Çıkış | Süre | Doğrulanan sonuç |
|---|---:|---:|---|
| 63312fbb hızlı | 0 | 33 s | 4/4 |
| 63312fbb kapsamlı | 0 | 923 s | 12 dizinde 80/80 |
| 63312fbb özgün kapı | 0 | 1 s altı | 69 olumsuz kontrol, yalnız üç varsayılan dizin okunuyor |
| 9c61ca27 `python3 -IB tools/denetim.py tam --out "$D/tam"`, yeni D | 0 | 823 s | 12 dizin, 80/80 çağrı ve 290 olumsuz kontrol |
| [Aynı 9c61ca27, Actions](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569833629) | başarılı | iş bazında kaydedildi | 7 iş, hızlı, araçlar, ömür, üç kapsam, kapı. [Kapı çıktısı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569833629/job/162661128426) |
| [5ac751c4 son okuyucuyla Actions](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574813522) | başarılı | adım bazında | 7/7, [152 oturum ve araçlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574813522/job/162676072636), [12 dizin, 290 olumsuz kontrol](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574813522/job/162678725139) |
| [8513c4bc son yerel tam denetim](nihai.tsv) | 0 | 755 s | 80/80, 12 dizin ve 290 olumsuz kontrol. Bu SHA’daki iş akışı değişikliği yalnız WARP içindir. [CI hızlı ve araçlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574928080) geçti, üç koşullu iş atlandı. |

[Özgün çıktı özetleri](temel.tsv) ile [yeni tam koşu](son.tsv) eşleştirildi. 80 çiftin 76'sında günlük baytları aynı. Son yerel tekrarda da aynı 76 özet eşleşti. Dört `test_measure` günlüğünün yalnız “Ran 14 tests in …s” süresi değişti. Farklı makine yükleri nedeniyle sürelerden performans sonucu çıkarılmadı. Otomasyonun sınırı yazılım makbuzlarıdır. [AYAR-01](YEREL.md), [FG-01](FG.md) ve [GL-X64-01](OPENGL.md) için ayrı kalan sınamalar ana hızlı veya tam komuttaki geçiş üzerinden kapanmaz.

| Kapsam | Tohumlar | Çağrı/tohum |
|---|---|---:|
| 1 | 221221, 325950, 430679, 535408 | 7 |
| 2 | 222222, 326951, 431680, 536409 | 7 |
| 3 | 223223, 327952, 432681, 537410 | 6 |

Tohum artışı 104729. 18 ayrı betik var. `audit_sequence` üç kapsamda çağrılıyor. Tohuma bağlı olanlar bu üç çağrı ile `menu_routes222`, `boil_filter222` ve `foveation210`. Toplam 24 tohumlu çağrı ve 14 sabit betiğin dörder kez yürütüldüğü 56 çağrı. 42 sabit tekrar yeni alan kapsamı sağlamaz.

## Bulgular ve karşı örnekler

| Kimlik | Kanıt, tekrar ve etki | Sonuç |
|---|---|---|
| KAPI-01 · P3, N dışı | [Özgün kapı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/tests/lemmylevni2/denetim_kapi.py#L78) yalnız standart tohumları döngüye alıyordu. Üç ayrı kopyada tur-3-537410 kaldırıldı, iç tohum değiştirildi veya 432681 makbuzu kondu. Özgün sonuç her defasında 0 ve 69 PASS. Beklenen ret. | [4f3852d4](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4f3852d4) ile `validate_all` tam küme, plan, SHA, çalışma ve dizin denetimleri eklendi. Üçü de artık reddediliyor. |
| KAPI-02 · P3, N dışı | [9c61ca27 öncesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/0fe6430c/tools/denetim.py#L99) doğrulayıcı SHA yeniden hesaplandığında altı sahte günlüğü kaçırdı. Yarım menü, eksik INT4, yanlış invalid sayısı, sıfır recorded ve unittest içinde sahte skip veya FAIL. | [9c61ca27](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9c61ca27) sonrası [doğrulayıcı](../../../tools/denetim.py#L114-L183) tamamlanma satırı, sayaç ve gerçek test yöntemlerini istiyor. Ayrıca her çağrının son başarı satırını çıkaran 20/20 yerel karşı örnek reddedildi. |
| KAPI-03 · P3, N dışı | [İlk genişletilmiş koşunun](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52567698819/job/162651260730) memory213 sonucundaki geçerli “cancelled buffers held” satırı işlem iptali sayıldı. Kapsam ve ona bağlı kapı kırmızı kaldı. | [0fe6430c](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/0fe6430c) yalnız başlı başına iptal satırını arıyor. Gerçek negatif iptaller hâlâ kalıyor. [İlk yeşil tekrar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568167934). |
| OTURUM-01 · P3, N dışı | İlk çevrimdışı okuyucudan altı ek bozuk DX9 örneği geçti. Yardımcı DLL hatası, olumsuz çıkış, başarısız HRESULT, yarım ya da yinelenen Present ve tamamlanmamış kopya. | 9c61ca27, [bridge](../../../tools/oturum222.py#L435-L601). 9c61ca27 örnekleminde 119 senaryo, 37 olay ve 27 kanıt reddi olmak üzere 64/64 yakalandı. Kalan 55 örnekte yanlış alarm 0. [Kurallar ve eşikler](OTURUM.md). |
| OTURUM-02 · P3, N dışı | [Ek karşı örnekler](OTURUM.md#ek-karşı-örnekler) DX9 yeniden başlatma, yardımcı hata metinleri, aygıt kaybı ve yinelenen aktarım kayıtlarını içeriyor. 144 senaryoyu önceki okuyucuyla çalıştırınca 16 eksik, 5 yanlış kural çıktı. | [2dbac4eb](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/2dbac4eb) ile [oturum bağı ve tekrar denetimleri](../../../tools/oturum222.py#L400-L566). Aynı 144 senaryoda 52 olay ve 31 kanıt reddi, yanlış alarm 0, kaçan 0. |
| OTURUM-03 · P3, N dışı | [Son görüntüde NR kesintisi](OTURUM.md#son-görüntüde-nr-kaybı) özeti başka bir geçerli ölçümle birlikte verildiğinde eski kod 0 döndürdü. | [5ac751c4](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5ac751c4) ile [kesinti ve geri dönüş](../../../tools/oturum222.py#L351-L375). 152 örnekte 90/90 beklenen kural çıktısı. Sekiz yeni örnek önceki 144’e eklendi. |
| SAYAC-01 · P3, N dışı | İlk yüksek örnekten sonra geç artış önceki denemeyi yanıltabiliyordu. Yardımcıda WDDM başarısızlığı oyun ölçümünü de kesebiliyordu. | 9c61ca27, [eğilim](../../../tools/kaynak222.py#L113) ve [süreç ayrımı](../../../tools/kaynak222.ps1#L49). Dokuz kaynak, dört uzun kayıt ve bir çift süreç kontrolü geçti. |

[Negatif kontroller](../../../tests/lemmylevni2/denetim_kapi.py) yalnız PASS yazısı, başarısız çıkışla birlikte doğru metin, yanlış SHA, tekrar, eksik iş veya adım, süresi geçmiş dosya, yanlış komut ve tohum gibi durumları içerir. [Gerçek alt süreçle üç kesinti](../../../tests/lemmylevni2/kesinti222.py) kısmi çıktıyı korudu. [Araçların Actions işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569833629/job/162658722089). Kapıdaki 290 kontrolün içinde temel 35 de vardır. Toplamı 325 saymayın. Yanlış alarm ve kaçırma oranları yalnız etiketli örnekler için geçerlidir.

## Yayımlama koşulları ile denetim dalının ayrılması

[Özgün ana 15 iş](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541181277) 157 gerekli adım geçti, diğer matrislere ait 19 adım atlandı. [İzole 11 iş](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541180871) 48 gerekli adım geçti, diğer matrislere ait 9 atlandı. Gerekli adım kaybı 0. [Envanterdeki 233 satırın sonucu](ozgun-test.tsv). İki iş akışı dosyasının özeti, ad, dal, olay, iş sayısı, kimlik, durum ve zaman bilgileri `tools/yayin_kanit.py` ile denetlendi. Özgün iş akışları, `tests/denetim.jsonl` ve yayın doğrulayıcısı korunuyor.

[Yayın ve ek işler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52561062029) tek deneme, ilk 2 iş başarılı, 11 ek işin 10'u başarılı. [Tüm adımlar](ozgun-yayin.tsv) sistem adımlarıyla 131 başarılı, 1 başarısız, 41 atlandı. Bunların 40'ı diğer matrislerin koşulları, 1'i DX9 kırmızısından sonraki kimlik özetiydi. Atlanan özet geçiş sayılmadı. Üç tarihsel koşunun da önceki denemesi yok. Yerel CLI üzerinden Actions dosya içeriğine yönlendirme reddedildi. [Salt okunur Actions doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569833719/job/162658721968) özgün ürün kodunda özgün üç inceleme kaydı ve ZIP ile `yayin` komutunu tamamladı. Eski okuyucunun kabul ettiği ek kırık dizin yeni okuyucuyla reddedildi. Yayın akışı başlatılmadı.

## Kurulum ve kullanıcı dosyaları

[Dağıtılmış aynı ZIP](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52566389300) üzerinde 7/7 iş. Temiz kurulum, onarım, üç önceki sürüm, Windows yükleyici ve ilk DX9 tekrarı. [Dil ve süreç matrisi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568168011) 9 başarılı, 1 başarısız iş. İlk 2.1.21 tr-TR denemesi önceki kurulumda kaldı. İki PowerShell kültürü için 2.1.22 onarımı ve kesilmiş işlemin geri alınması x86 ve x64'te geçti. Gerçek oyun çalıştırılmadı. Oyun EXE'si ve kullanıcı dosyaları denemeye özel kopyalardı.

**KUR-221 · önceki sürüme özgü işlev kaybı, N dışında.** [Kırmızı başlangıç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568168011/job/162652884988) Türkçe Windows'ta 2.1.21'in [Get-LmPackageIndex](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/9532cdcd5d791e10b106ff6b1c886a3a044bd35a/lemmylevni/Recovery.ps1#L18-L33) içindeki kültüre bağlı karşılaştırmanın geçerli manifesti reddetmesi. [2.1.22 okuyucusu](../../../lemmylevni/Recovery.ps1#L18-L33) büyük ve küçük ASCII harfleri ayrı kabul ediyor. [Yeniden deneme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569107365/job/162656169946) sadece geçici Windows kullanıcısının 2.1.21 kurulumunu en-US yaptı. 2.1.22 çağrısından önce yeni PowerShell ile tr-TR doğrulandı. Her iki mimaride yükseltme, kaldırma ve yeniden kurulum geçti. Eski sürümün Türkçe temiz kurulumu başarısız kalmaya devam ediyor.

[60 ayrı SHA-256 kayıt satırı](kurulum.tsv). Önceki üç sürüm × iki hedef kültür × iki mimari. Her kombinasyonda özel INI, profil, başka mod ayarı ve kayıt dosyası için önce, yükseltme, kaldırma, yeniden kurma, tekrar kaldırma özetleri eşleşti. EXE de sınayıcı tarafından denetlendi. [Kullanıcı dosyası testi](../../../tests/lemmylevni2/kurulum_dil222.ps1) Türkçe İ/ı ve boşluk içeriyor. Kırık işlemde vekil geri yüklendi, kurulum kaydının bütünlüğü ayrıca doğrulandı.

**PAKET-NEG · kasıtlı hatalar, N dışında.** Yayımlama tanımındaki paket sınaması ve [package_info](../../../tools/yayin_kanit.py#L77-L111) özgün arşivi kabul etti. İki ters PE mimarisi, iki eksik model, hatalı özet biçimi ve yanlış özet reddedildi. Merkezi dizinden önce 391.118.848 baytta kesilen ayrı kopya BadZipFile ile reddedildi. Sonuç 7/7 beklenen ret. Kaynak ZIP yeniden özetlendi. Ek olarak Windows'ta bozuk manifest ve yarıda kesilen işlemler için [culture222](../../../tests/lemmylevni2/culture222.ps1), [waw222](../../../tests/lemmylevni2/waw222.ps1) ve [upgrade222](../../../tests/lemmylevni2/upgrade222.ps1) çalıştı.
