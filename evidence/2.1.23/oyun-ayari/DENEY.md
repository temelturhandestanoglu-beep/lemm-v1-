# Deney defteri ve kabul sınırı

## Başlangıç

Yalnız `arastirma/oyun-ayar-onerisi` dalında çalışıldı. İlk yerel ve uzak uç `b6919c04815a3e6580cdbc34ab31786b551ddbe8`, ağaç `50332858fe97f9323a7bedc331b63c4715e84575`, üst kayıt `474d2682c2b8678b74cf009d5a2f0b2eebb2d17a`. Çalışma ağacı temizdi. Uzakta ek kayıt yoktu. Kurallar ve proje rehberi `ana@02a6a45fffd98ea05520c77fddb3de2072af9fa6` üzerinden okundu. 2.1.22 kod tabanı `63312fbb`, 2.1.20 kararlılık ve geri dönüş referansı `ad0e36ff`.

Başlangıçta `GameAdvice.h::Series` üç farklı NR kaynağını denetliyordu. `GameAdvicePanel.h::Panel` genel metin gösteriyordu. Her pozitif Silver Optimized seviyesi aynı sayılıyor, aygıt, renk, gerçek kare maliyeti ve oyun kaydı karara bağlanmıyordu. İlk `game_advisor.cpp`, `status222.py` ve `timing_review217.py --restore-tree` geçti. İlk geri yükleme ağacı `aa5869da36a50c13e96420dfe29485d5ea19bd30`.

## Tekrar çalıştırma

Linux x86-64, Debian 13, GCC 14.2, Python 3.12.14. Aşağıdaki ilk komut danışman sınamalarını ve ters farkı çalıştırır. Kaynak denetimi kayıtlı HEAD'i de okur.

```sh
python3 -IB tests/lemmylevni2/advice_check.py
```

Geniş sınama için `tests/ci_vulkan218.sh` içindeki Vulkan-Headers kaydının (`69adb3b9f65bd88e3b1794dc04dd3a9de660f13b`) include dizinini `LEMMYLEVNI_VULKAN_HEADERS` olarak tanımlayın. SimpleIni için deponun sabitlediği `6048871e` kullanıldı. `cleanup222.py` ayrıca geçmişteki `d0cff7863364c86dece00a3cd44921d6da5492aa` nesnesini okur.

```sh
python3 -IB tests/lemmylevni2/run.py
for test in profile218 profile221 menu_round222 menu_routes222 ghost503_runtime cronos216 diagnostics220 input217 cleanup222 stability222 drain_wait223
do
    python3 -B "tests/lemmylevni2/$test.py" || exit 1
done
```

## Sonuçlar

Kod ve sınama kaydı `b4dda337be5f53f9816f1ee856d4f9ffd149387e`. Sonraki belge kaydı kodu değiştirmez. Yerel CPU sınamaları kullanıldı. Bu araştırma dalında paket veya yayın işi başlatılmadı. CI koşu numarası yok.

| Sınama | Sonuç |
|---|---|
| `advice_check.py` | Geçti. Beş C++20 programı, ASan/UBSan, benzetilmiş Win32 bağdaştırıcısı, gerçek ImGui, sayaç, envanter, ters fark |
| `run.py` | İlk ara koşu 40/40, son koşu 41/41. FG koruması ve Vulkan işlevlerini taklit eden Frame Reuse deneyi dahil |
| `status222.py` | 308 piksel, %100/125/150/175, TR/EN, düğme etkinleştirme, onay anında renk bilgisinin kaybı ve A ölçümünün eskimesi, geri alma, 100 işlem çevrimi, 50.000 yayın ve 50.000 okuma geçti |
| `advice_profile.cpp`, `advice_live.py` | Aynı adlı iki EXE, farklı API, köprü PID uyuşmazlığı, sürüm farkı, eksik ve bozuk kayıt, eski revizyonla yazma/silme ve tek oyunu unutma geçti. Dosya işlemleri Linux üzerinde, Win32 çağrıları taklitle sınandı |
| `advice_comparison.cpp`, `benchmark222.py`, `audit_sequence.py` | Gerçek ve oluşturulan girdilerin ayrılması, geç gelen iş, duraklama ve kayıp veri geçti. Bağımsız olay sınaması 64 geçerli, 448 geçersiz dizi. Yapay saat örneğinde 4.500 giriş aralığına eklenen 9.000 ara kare ortalamayı değiştirmedi |
| `profile218.py`, `profile221.py`, `menu_round222.py`, `menu_routes222.py` | Geçti. 4.608 SimpleIni profili, 420 ek hızlı geçiş çevrimi, 700 seçim/kayıt, bağımsız güç ve ortak güce dönüş, 4.096 menü düzenlemesi |
| `ghost503_runtime.py`, `cronos216.py`, `diagnostics220.py`, `input217.py`, `cleanup222.py`, `stability222.py`, `drain_wait223.py` | Geçti. Mevcut korumalar, alt alan, biçim değişimi ve hata yolları denetlendi. 23 kontrollü bekleme örneğinde beklenmeyen HRESULT yok |
| `inventory_status222.py`, `advice_review.py`, `timing_review217.py` | 758 seçenek ve 747 denetim. Sekiz dosyanın önceki baytları geri elde edildi. Her dosyanın tek baytlık bozulması reddedildi. Kod kaydındaki geri yükleme ağacı `12b81d0f319912b22a3c2564d51db20e971285de` |

### Oyunları sırayla dışarıda bırakma

[Anonimleştirilebilen girişler ve beklenen sonuçlar](../../../tests/lemmylevni2/advice_games.cpp). Kurallar önce sabitlendi. Her oyun grubu bütün olarak dışarıda tutuldu. İlk grup bilinmeyen oyundu. Ad ve kimlik kaldırılarak aynı sinyaller tekrar işlendi. Hiçbir karar değişmedi. Öğrenen bir model eğitilmedi. Aşağıdaki sayılar elle tasarlanmış güvenlik ve uygunluk örneklerine aittir. Oyunlar açılmadı. Tablodaki geçerli koşullar yalnız deneme teklifinin yapılabilmesini ifade eder.

| Grup | Deneme önerisi | Koru | Örnek koşullar |
|---|---:|---:|---|
| Bilinmeyen | 2 | 3 | Kimliği gizlenmiş geçerli SR, tek gerçek geçiş, eksik API, farklı GPU veya eksik süre |
| CoD2 | 0 | 2 | 32 bit son görüntü, yapay derinlik ve merkez ağırlıklı ızgara |
| WaW | 0 | 2 | Ortak host, etkin veya kapanmış NR |
| AC IV Black Flag | 0 | 2 | DXGI x86 ve zaten seçili referans |
| Black Flag Resynced | 1 | 1 | Gerçek derinlik kaybı ve karşı örnek olarak doğrulanmış Pre-SR |
| Cronos | 1 | 2 | 1705 ile 1708 genişliği çelişkisi, uzun kare, tutarlı kaynak |
| Witcher 3 | 1 | 1 | DX11 Post-SR, DX12 alan uyuşmazlığı |
| RE Engine | 1 | 3 | Bildirilen HDR, belirsiz doğrusal alan, model geri dönüşü ve kilit |
| **Toplam** | **6/22** | **16/22** | Beklenen kararla uyuşmazlık 0/22 |

| Aynı girdiler üzerinde kural | Doğru teklif / 6 | Hatalı teklif / 16 | Kaçırılan / 6 | Doğru koruma / 16 |
|---|---:|---:|---:|---:|
| Yalnız başlık eşleşmesi, yeni başlıkta koru | 0 | 0 | 6 | 16 |
| Her durumda referans | 6 | 16 | 0 | 0 |
| Uygunluk ve kilitler | 6 | 5 | 0 | 11 |
| Uygunluk, kilitler ve ölçüm | 6 | 0 | 0 | 16 |

Senaryo kaynakları arasında [CoD2](../../2.1.22/COD2.md), [AC kilit kaydı](../../2.1.17/ac-lock.md), [Cronos](../../2.1.16/cronos.md), [Witcher 3 alt alan testi](../../../tests/lemmylevni2/input217.py), [RE renk yolu](../../2.1.21/README.md) ve [eski oyun analizleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/02a6a45fffd98ea05520c77fddb3de2072af9fa6/evidence/2.1.16/oyun-analizi/README.md) bulunur. Sinyaller sentetik olarak birleştirildi. Eski kayıtlardan güncel kalite, Sade gücü veya FPS sonucu devralınmadı.

Örneğin CoD2 ve WaW aynı sunum sürecini kullansa da doğrulanmış oyun yolları ayrıdır. Yardımcı sürecin hızından oyun hızı çıkarılmaz. Cronos örneğinde etkin alan tutarsızsa teklif verilmez. Aynı adla yeni boyutlarda yeniden kanıt gerekir. Kimliği bilinmeyen oyunda koşullar doğrulanabiliyorsa oturumluk karşılaştırma mümkündür. Ortak host veya doğrulanmamış yol için kalıcı kayıt açılamaz.

## Başarısız ve elenen denemeler

- Başlangıçtaki envanter testi `AYARLAR.tsv` güncel olmadığı için başarısızdı. Yeni taslak sürgüsü de ilk taramada bağlanmamış denetim sayıldı. Yalnız bu sürgünün iki olası alanı tanımlandı. İki TSV yeniden üretildi. Sahipsiz kontrolü reddeden sınama korunuyor.
- İlk genişletilmiş `game_advisor.cpp` geçersiz model seviyesi 5 kabul edildiğinde durdu. Geçersiz seviye ve yol engellendi. Mimari veya geriye giden model zamanı seriyi sıfırlıyor.
- Yeni koşul, işlem ve kayıt testleri ilgili sınıflar eklenmeden derlenmedi. İlk maliyet testi raporda nesil bulunmadığı için durdu. Aynı ölçümün kimliği, bitişi ve gerçek akışı raporla bağlandı. Başkasının başlattığı, iptal edilen, eski veya başka koşula ait ölçüm reddediliyor.
- İlk matris denemesinde `MissingDepth` adı mevcut sabitle çakıştı. Win32 taklidinde ilk derleme MSVC'ye ait `sscanf_s` ve günlük makrosunu bulamadı. Test bağlamı düzeltildi. Test beklentileri gevşetilmedi.
- Ek ImGui testinde A ölçümünün süresi önizleme ile onay arasında doldu. İlk çalıştırmada Sade 3.00 seçimi eski öneriyle değişti. Öneriden gelen taslağın kaynağı artık saklanıyor. Onayda ölçüm eskimişse veya yeni ölçüm başlamışsa taslak iptal ediliyor. Aynı sınama ve elle seçilen ayrı deneme geçti. Menü satırları değiştiği için envanter tekrar üretildi.
- EXE tablosu yeni başlıklarda tüm geçerli teklifleri kaçırdı. Her zaman Sade 2.00 yaklaşımı 16 örnekte gereksiz teklif verdi. Bu iki yaklaşım üründe kullanılmıyor. İndirme veya yayın paketi gerekmedi. 404 bir ürün hatası olarak sınıflandırılmadı.

## Açık sınırlar ve fiziksel pilot

- Windows DLL derlemesi, gerçek cihaz, WARP, yazılımsal GPU ve oyun içi görüntü kabulü yapılmadı. Kullanıcı kabulü, geri dönüş oranı ve en kötü oyun bilinmiyor. Gerçek görsel fark, geçiş takılması, giriş gecikmesi, tepe ve boş VRAM, FPS maliyeti ve %1 hedefi açık. Dosya yazma hataları ile Windows'ta eşzamanlı süreç ve kapanış davranışı fiziksel doğrulama gerektiriyor.
- Kullanıcı aynı sahneyi kendisi tekrarlar. Isınma önceki geçmişin tamamen temizlendiğini garanti etmez. Dinamik çözünürlük çok sık değişirse teklif çıkmayabilir. Renk bildirimi olmayan yerel 8 bit yol çekimser kalabilir. Model değişimi, kayıtların otomatik uygulanması ve ölçümsüz filtre önerileri kapsam dışında tutuldu.
- İlk pilotta RX 9070 XT üzerinde her oyun ve API için aynı kayıt noktası, kamera rotası, girdi ve çıktı, renk, model, FG ve profil kullanılmalı. En az beş eşlenmiş tekrar, dengeli AB/BA sırası, her kolda 3 saniye ısınma ve 90 saniye ölçüm planlanır. İlk hazırlık ve yükleme ayrı kaydedilir. 2.1.20, 2.1.22 ve `474d2682` ayrı karşılaştırma kollarıdır. Yeni derlemede kapalı, salt gösterim, onaylanmış tek değişiklik ve geri alıp yeniden açma ayrı ölçülür.
- Görüntü kabulünde kör tercih, HUD ve ayrıntı, parlak ve koyu taşma, hareket izi, titreme ve renk ayrı izlenir. Bir kusur başka ölçütteki artışla kapatılmaz. Koşu başına gerçek FPS kaybı `100 × (1 − aday / kontrol)` ile ve oyun başına güven aralığıyla raporlanır. Üst sınır %1'i aşarsa hedef açık kalır.
- Gelecekteki birleşim deneyi için sekiz durum tümü kapalı, yalnız hale, yalnız iz, yalnız danışman, hale+iz, hale+danışman, iz+danışman ve üçü açık olarak ayrılır. Danışman açıkken salt gösterim ve onaylı uygulama da ayrı koşulur. Bu dalda birleştirme yapılmadı. Ortak durum örnekleri ve `AmdBridge.cpp`, `PresentExperimental.h`, `MochizukiBackend.cpp` değişiklikleri birleşim sırasında tekrar denetlenmelidir.

## Kayıt sırası

1. `35cd115` bağımsız karar ve geçerlilik kuralları.
2. `9170364` geçici tek alan işlemi, kilit ve oyun kaydı.
3. `0c355c3` izlenen sinyaller ve kare maliyeti.
4. `e6b65f7` canlı menü, onay, ölçüm eşleşmesi ve envanter.
5. `69b81e7` oyun matrisi, Win32 taklidi ve tek komutla doğrulama.
6. `b4dda33` onay anında süresi dolan önerinin iptali ve ImGui gerileme testi.

Saf kurallar ve testler bağımsız incelenebilir. Canlı uygulama, dosya işlemleri ve ölçüm yorumu fiziksel kabul tamamlanana kadar deneysel kalır.
