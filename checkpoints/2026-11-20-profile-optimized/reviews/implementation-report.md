# Normal profil kaydetme, yükleme ve geri alma

Kaynak tabanı `7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c`. Dal `stabilization/profile-optimized-20`. Testler commit öncesi bu çalışma ağacında çalıştırıldı. Önceki dondurulmuş ağacın veya o revizyondaki ürünlerin sonuçları değiştirilmedi.

## Sonuç

Kullanıcının seçtiği Optimized tercihi artık normal profil içinde açık bir Boolean alanıyla saklanıyor. Optimizasyonu o anda çalıştırabilen GPU, etkin model, ACO veya INT4 koşulları tercihin değerini belirlemiyor. Eski Schema=1 profillerde alan yoksa yükleme sırasında yakalanan güncel tercih devralınıyor. Açık tercihi içeren bir profil bu değeri değiştirebiliyor. Başarılı geri alma, önceki tercihi anlam bakımından geri getiriyor; kanonik tam profil yazımı eski alias yazımını veya Optimized anahtarının başlangıçtaki yokluğunu bayt bayt geri getirmiyor.

| Üretim dosyası | Değişiklik |
| --- | --- |
| `OptiScaler/dlssnr/backend/LemmylevniControls.h` | İç kontrol yapısının sonuna saklı kullanıcı tercihi eklendi. |
| `OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h` | Gerçek parser sonucunu okur. Tam ayar yazımında Optimized üretilir. Kısmi yazımda yalnız tercih değişmişse veya Model yazılıyorsa açık Optimized üretilir. İlgisiz düzenleme alias'nın yazımına dokunmaz. |
| `OptiScaler/dlssnr/backend/MochizukiNamedProfiles.h` | Network/Optimized mevcut katı Boolean doğrulamasına eklendi. Schema=1, mevcut model listesi, Merge ve işlem sırası korunur. |
| `OptiScaler/dlssnr/backend/LemmylevniPageSettings.h` | Sayfa sıfırlaması modeli Classic'e getirir ve yakalanmış bağımsız Optimized tercihini korur. Disk yazımı başarılı olduktan sonra host ve yerel önizleme sıfırlanır. |

Dört üretim ve beş test dosyasının tam yolları ve SHA-256 değerleri `implementation-files.json` içindedir. Test değişiklikleri `tests/lemmylevni_settings_store.cpp`, `tests/mochizuki_model_alias20.cpp.in`, `tests/optimized_alias_menu_flags.cpp.in`, `tests/optimized_alias_profile.cpp.in` ve `tests/test_mochizuki_model_alias20.py`. Var olan CPU workflow çağrısı yeni senaryoları çalıştırır. Üretim INI'si ve model dosyaları değişmedi.

## Aynı probun eski ve yeni sonucu

Dış RED kaydı `../continuation20/profile-optimized-followup/RESULT.json` ve `run.log`. Frozen7 üzerinde gerçek Capture/SaveDocument/Serialize/Parse/Prepare/Persist/Commit ve undo başarıyla dönmesine rağmen optimizasyon ilk tam yazımda kayboldu. Süreç 17 ile çıktı. Eski hata yeniden sayım amacıyla çalıştırılmadı.

Aynı üretilmiş C++ kaynak dosyasının SHA-256 değeri `9b601de32d408623a650f9860f7dd81d5ffc9bb2e3be1257e2965a3092f3351e`. Bu dosya yeni çalışma ağacının başlıklarına karşı derlendi. Özgün probun içine gömülü üretim fonksiyonlarının kaynakları da kontrol edildi. Derleme 0, yürütme 0. Profil artık Optimized alanını içeriyor. Yükleme ve geri alma sonrasında tercih true kaldı; çağırıcı ağ değeri her iki aşamada da 3 oldu.

`E=.superpowers/sdd/profile-optimized-20261120` tanımıyla kökten çalıştırılan komut `python3 "$E/rebind-probe.py"`. Derleyici argümanları, yürütme komutu, kullanılan gerçek proje başlıkları, ek güncel kaynak kimlikleri, salt-okunur RED kimliği ve log özetleri `probe-green/result.json` içindedir.

## Sayfa sıfırlamasındaki uyumluluk kararı

Önceki audit'in “sıfırlama false yazar” önerisi, eski programın kurulu INI'ye yaptığı gerçek işlemle uyuşmuyordu. Frozen7 tam yazımı Optimized anahtarı üretmediği için kurulumdan gelen açık `Optimized=1` korunuyordu. Üç dosyalık ilk aday bu ayarı sıfırladı. Bu nedenle dördüncü üretim dosyasında ayrı tercih sıfırlama sırasında taşındı.

| Girdi | Frozen7 eski gerçek sonuç | İlk aday | Son aday |
| --- | --- | --- | --- |
| Paketle gelen birebir INI, açık true | true | false | true |
| Açık false | false | false | false |
| Yalnız `Model=OpTiMiZeD` | false | false | true |
| Kalite tercihi olmayan Small | false | false | false |

Her durumda sıfırlanan model Classic. Yalnız alias'nın taşıdığı true tercihini korumak, kanonik Model yazımında eski programın kaybettiği bilgiyi koruyan bilinçli düzeltmedir. Tablo `reset-differential/reset-probe.cpp` ile gerçek `ResetPage`, `PageDefaults`, `ReadOptions`, `Updates`, `document::Update` ve `Parse` işlevlerinden elde edildi. Eski davranış için derleme `g++ -std=c++20 -I../lemmylevni-optimized-alias "$E/reset-differential/reset-probe.cpp" -o "$E/reset-differential/prior7"`; yeni iki aşamada `-I.` kullanıldı. Her program `packaging/v20/tests/fixtures/opennr/dlssnr-amd.ini` argümanıyla yürütüldü. Derlemeler 0; yürütmeler sırasıyla 0, 17 ve 0. İlgili log ve kodlar `reset-differential/` dizinindedir. İlk adayın 105/105 koşumu ve ilk değerlendirmesi yalnız `before-reset-fix/` altında geçmiş kanıt olarak tutuldu.

## Son adayın odaklı kontrolü

```bash
E=.superpowers/sdd/profile-optimized-20261120
python3 tests/test_mochizuki_model_alias20.py --out "$E/host-green"
```

Runner 0. Gerçek ImGui kitaplığı, host ve assets derlemeleri 0. Host **111/111** ve assets yürütmesi 0. Kaynak hash'leri ve kesin komutlar `host-green/results.json`; sonuç satırları `host-green/host-run.log` ve `host-green/assets-run.log`.

Testler gerçek üretim Capture → SaveDocument → Serialize → Parse → ApplyDocument → Merge → Prepare → PersistNetwork → Commit → undo yolunda değişen ve değişmeyen kullanıcı tercihlerini ayırır. Her iki yöndeki true/false aktarımı, iki değer için eski profil mirası, kısmi Boolean profil, dört kabul edilen değer, hatalı ve tekrarlı değerlerin reddi, geçerli model düzenlemesinde aynı örtük tercihin açık yazılması ve modelden bağımsız tercih düzenlemesi denetlenir. Model/INT4/LUT önkontrolleri ve yazım işleminin lock/read/stage/publish hatalarında dosya, host/LUT ve var olan geri alma hedefinin korunduğu sınanır. Başarısız geri alma aynı hedefle tekrar denenebilir. Karşılaştırma esnasında yalnız Optimized değişmesi eski hedefi geçersiz kılar. Dört sıfırlama girdisinin her birinde gerçek disk yazımı ve başarısız yayın ayrı önermelerdir.

Diğer odaklı kontroller aşağıdaki komutla çalıştırıldı. Beş derleme ve beş yürütme sıfırla tamamlandı.

```bash
for t in lemmylevni_page_reset lemmylevni_settings_store nr_optimized_baseline136 mochizuki_named_profiles mochizuki_profile_transaction
do
    g++ -std=c++20 -I. -Iexternal/vulkan/include -Ithird_party/mochizuki/windows/src/core -IOptiScaler/dlssnr/backend -IOptiScaler/dlssnr/backend/mochizuki_runtime -IOptiScaler tests/$t.cpp -o "$E/compat/$t" > "$E/compat/$t-compile.log" 2>&1 && "$E/compat/$t" > "$E/compat/$t-run.log" 2>&1 || exit 1
done
```

## Ölçüm kapsamı

Linux CPU'da gerçek profil, parser, yazma dönüşümü, işlem ve çağırıcı seçim kodu çalıştı. Win32 mutex, öznitelik ve yayın işlemleri kontrollü disk sınırlarıyla karşılandı. LUT ve cihaz uygunluğu kontrollü başlatma/hata girdileridir. Model dosyalarının sentinelleri gerçek ağırlık değildir. İşlemdeki read hatasının test edilmesi, ayrı Capture okumasının geçici hatalarını raporlayabildiği anlamına gelmez; mevcut `LemmylevniControls::Read` bu durumda boş ayarları ayrıştırır. İşlemler arası eşzamanlılık, Windows ürünü, gerçek GPU, model dönüşümü, oyun ve kararlı sürüm kabulü bu koşularla ölçülmedi. Yeni Options alanı iç C++ yapısını değiştirir; eski ve yeni nesne dosyalarını karıştırma uygunluğu iddia edilmez.
