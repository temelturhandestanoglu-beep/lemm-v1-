# D son CPU fixture bakımı

Ortak kaynak değiştirilmedi. Yama, `6a8391046e1f605a9d33383150bdbf0031f40be7` / ağaç `147d0da2a2af34ade328efbe4e4b8a9147a4c138` üzerine kurulan scratch overlay'de doğrulandı. Devam eden 53 grup koşusu bitmeden uygulanmamalı.

- Yama: `prepared/D-final-fixtures.patch`, 12.572 bayt.
- SHA-256: `be56271220f81c7b337e07d9ed74049c886896d8e24a2954303acc5ef2418202`.
- Kanıt: `prepared/D-final-fixtures-evidence/results.json`.
- Kanıt SHA-256: `91be8e882265912d9ca980b32dcb12e44eca8c2789982761a96e364ef7a59de8`.
- `git apply --check --whitespace=error` sonucu 0. Ortak repo temiz.

## Değişiklikler

| Dosya | İlk hata | Fixture bakımı |
|---|---|---|
| `tests/foveation_present_fixture.cpp.in` | Gerçek Submit gövdesinde yeni cut alanları tanımsız. | NR-only vakalarında `submitCut=false`; gerçek FrameStamp tipi; beklenmedik cut çağrısında hata atan sınır. 36 eski vaka korundu. |
| `tests/test_nr_live_diagnostics.py` | Gerçek completion ifadesinde `orderedFg/useF5` tanımsız. | Eksik alanlar; eski kontroller ve 5 unittest korundu; gerçek ordered F5, unordered F5, Legacy ve snapshot dalları ayrıca çalıştırıldı. |
| `tests/test_daniel_idle24.py` | EvaluateState sonrası eski metin sınırı bulunamıyor. | Yeni `readerMatches` bildirimi sonrası sınır olarak seçildi. EvaluateState koşulu/çağrısı aynen alıntılanıyor. 71 eski vaka ve C++ sürücü değişmedi. |
| `tests/test_anr_routes.py` | Paylaşılan Config mock'unda pacing alanı ve `readString` üçüncü argümanı eksik. | Mevcut `auto` varsayılanı; lowercase/auto INI semantiği; gerçek pacing Load ve ayrı bölümdeki gerçek Save ifadesi. Eski 9 vaka + 1 yeni option roundtrip; bu compose'u kullanan 12 kombinasyon vakası korundu. |

Üretim kaynağı, varsayılanı veya tanılama sarmalayıcısı değiştirilmedi. Önce/sonra 10.261 üretim dosyasının SHA-256 listeleri aynı. Dört dosyada taranan 70 + 20 + 0 + 19 eski assertion satırının tamamı korundu; Daniel C++ vaka sürücüsü hiç değiştirilmedi.

## Gerçek koşular

Son seçilmiş komutlar 9/9 başarılı:

| Komut/test | Sonuç |
|---|---|
| Foveation present | 36/36 |
| NR live diagnostics | 5/5; dört ek gerçek dal kontrolü dahil |
| Daniel idle | 71/71 |
| Ortak ANR routes | 10/10: eski 9 ve yeni 1 |
| FG/NR combinations | 12/12 |
| pre-SR admission | Mevcut toplu assertion koşusu başarılı; ayrı vaka sayısı uydurulmadı |
| Depth crossing recovery | 14/14 |
| Depth freshness | Tüm raporlanan kaynak yolları başarılı |
| Packaging v2382 | 34/34 unittest |

İlk 13/21/22/35 hataları davranış RED değildir: üçü fixture derleme, biri alıntı sınırı hatasıdır. İlk kayıtlar kanıta kopyalandı.

Hazırlık sırasında eklenen ANR roundtrip kontrolü ilk denemede Save alıntısının pacing satırını içermediğini gösterdi; gerçek Save ifadesi eklenince geçti. İlk pre-SR scratch çağrısı kanonik ASAN/LSAN ortamını taşımadığı için LSan/ptrace kurulum hatası verdi; `packaging/v113/run_cpu.py` içindeki mevcut `detect_leaks=0` ortamıyla aynı test tekrar geçti. Bu iki ara başarısızlık silinmedi.

Bu sonuçlar yeni temiz commit üzerindeki tam 53 grup kapısının yerine geçmez. Native ürün derlemesi 0; Windows/GPU/oyun testi yapılmadı.
