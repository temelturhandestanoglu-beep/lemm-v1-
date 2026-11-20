# Optimized model adları · Prepare ve Refresh

Taban `56dbca1a27116e3be0d56e6f946ab4a856028c3f`, dal `stabilization/optimized-alias-20`. Çalışma dizini `/workspace/scratch/6421d6e9d4e7/lemmylevni-optimized-alias`.

Kurucu, açık `Model=CC_SILVER_AARDWOLD_OPTIMIZED` ve `Model=OPTIMIZED` seçildiğinde Classic temel dosyasını arıyor. Açık `Optimized=0` aynı temeli kullanır. İlk olarak eklenecek test beklentileri yazıldı ve dondurulmuş56 seçim helper'ı ile gerçek Prepare/Refresh davranışları çalıştırıldı. Bu iki adın kabulü için helper'da yalnızca tam değeri eşleyen ASCII ifadesi genişletildi. Model dosyaları, dosya adları, boyutları ve model SHA pinleri değişmedi. `Optimized` tercihinin çalışma zamanındaki kalite anlamı ve C++ sonucu ayrı görevin konusudur.

## Değişiklik ve kimlik

| Dosya | Değişiklik |
|---|---|
| `packaging/v20/installer-model-selection.ps1` | İki tam isim, var olan Classic ailesiyle eşleşiyor. Aynı fonksiyon iki kurucu yolunu da besliyor. |
| `packaging/v20/installer-model-selection.patch.json` | Yeni helper SHA256 kaydedildi. |
| `packaging/v20/test_model_selection.py` | Beş gerçek Prepare, dört gerçek Refresh vakası eklendi. Mevcut 70 beklenti korundu. |

| SHA256 | Önce | Sonra |
|---|---|---|
| Helper | `0cc167f5afe7f91984292da8068e6e8e255dc14adc9daa4eafce776546773806` | `1fd59396e6afee49e4271ff9b4317713974d71d71d2f1768cdb7e15421a8a1ed` |
| Patch spec | `5fc0f0fc20b30b9ab6081224a1f7ba7cd5d1c3a28f77f792d8863b2b70253d37` | `b2b84d278d32e59a4e5be3720159be010c7ebea706b692c4482e7ac15f7c3095` |

İki patch hedefi yapısal karşılaştırmada aynı. Paketlenmiş assets.ps1 SHA256 `bcf3853597de598c0ba32532fa7fb1c339ecc25f8922fabef4d0eaa316303149`; components.ps1 SHA256 `57c6c90383c982c3df2a6a055e442bdc8f83dfdb8bd7c0ce1092d11912b4ee23`. Builder helper'ı sabit spec kimliğine doğrular ve spec'in güncel digest'ini provenance kaydına alır. Ek bir builder sabitinin değiştirilmesi gerekmedi.

## Dokuz yeni beklenti

| Vaka | Beklenen sonuç |
|---|---|
| Prepare, uzun ad, Optimized=0 Model'den önce, yalnız legacy Classic | Hazır. Tercihe bağlı INT4 aracı hata döndürürse FP8 kurulabilir. |
| Prepare, kısa ad, karışık harf/BOM/satır içi yorum, Optimized=0 Model'den sonra, yalnız CC Classic | Hazır. Kabul edilen CC ağırlığı klasik çalışma zamanı adına sahnelendi. |
| Prepare, uzun ad ve yalnız sağlam Small | Classic yokken Small hazır. |
| Prepare, kısa ad, sahnede kalmış bozuk Classic ve sağlam Small | Doğrulanmamış Classic nedeniyle reddedilir. |
| Prepare, uzun ad, açık INT4, yalnız sağlam Classic | INT4 üretimi başarısız olduğunda eksik INT4 bildirilir. |
| Refresh, uzun ad, OptiScaler.ini stage'de, Network dosyası oyunda, zıt stage Network kopyası | Oyun Network INI'sine ve gerçek Classic'e göre hazır. |
| Refresh, kısa ad, x86 OptiScaler64 staging, zıt oyun/root kopyaları, yalnız CC Classic | Doğru stage yolundaki CC Classic ile hazır. |
| Refresh, uzun ad, doğrulanamayan kurulu legacy Classic ve sağlam Small | Makbuz hazır göstermez. |
| Refresh, kısa adı izleyen açık Small ve Optimized=true, yalnız Classic | Son Model Small olduğundan makbuz hazır göstermez. |

## Komutlar ve kanıtlar

Alttaki komutlar için `ps=../build-tools/pwsh-7.4.6/pwsh` ve `e=.superpowers/sdd/optimized-alias-20261120`. Tüm Python çağrılarında `-B` kullanıldı. Her koşucunun çıktı dizini ilk çalışmada yeni oluşturuldu.

| Komut | Çıkış | Sonuç |
|---|---:|---|
| `python -B packaging/v20/test_model_selection.py --pwsh "$ps" --out "$e/installer-red" > "$e/installer-red.log" 2>&1` | 1 | RED **73/79**. Yeni beklentilerin altısı dondurulmuş56 işlevleriyle uyuşmadı. |
| `python -B packaging/v20/test_model_selection.py --pwsh "$ps" --out "$e/installer-green" > "$e/installer-green.log" 2>&1` | 0 | GREEN **79/79**. Bütün PowerShell vaka süreçleri 0 döndü; INI ve oyun dosyalarının işlem öncesi/sonrası bayt kontrolleri geçti. |
| `python -B packaging/v20/test_model_aliases.py --pwsh "$ps" --out "$e/alias-green" > "$e/alias-green.log" 2>&1` | 0 | 16/16 alias testi. |
| `python -B packaging/v20/test_builder.py > "$e/builder-green.log" 2>&1` | 0 | 11/11 paket oluşturma sözleşmesi. |
| `git diff --check -- packaging/v20` | 0 | Whitespace kontrolü geçti. |
| `git diff --binary --full-index HEAD -- packaging/v20 > "$e/installer.patch"` | 0 | Üç dosyalık bağımsız inceleme diff'i. SHA256 `28d3b1df6048a31a5d040635cbf52a6e9c2515c488d7e92bba4daeb7cbb3e5d5`. |

Tam vaka beklentileri, gözlenen hata kimliği, makbuz sonucu, test edilen betik SHA'ları ve INI/oyun baytı kontrolleri `installer-red/results.json` ve `installer-green/results.json` içindedir. Her çalıştırma dondurulmuş 1.6.4 fixture'lardan yola çıkar ve gerçek 2.0 builder yamasını bağımsız bir geçici ağaçta uygular. RED koşusu kendi betik kopyasını üretim değişikliğinden önce oluşturmuştur.

## Sınırlar

Gerçek Prepare/Refresh, dosya keşfi, kopyalama, yol çözümleme, profil ve makbuz kodu POSIX üstünde PowerShell 7.4.6 ile çalıştı. Fixture'larda geçici dosyaların ölçülen hash'leri bilinen model/araç pinlerine eşlendi, CC alias için ürünün gerçek boyutu kullanıldı. Dönüştürücü/çıkarıcı süreçleri kontrollü POSIX stand-in'leridir. Gerçek model, optimize ağırlık türetimi, GPU, Windows işletim sistemi ve oyun çalıştırılmadı. Kurucunun bütünü, altı PE üretimi ve paket/kurulum matrisi bu işin kapsamına alınmadı. Commit, indexleme ve uzak sisteme yazma yapılmadı.

Kontrolör, `installer.patch` ile sonuç JSON'larının bağımsız incelemesinden sonra C++ değişikliğiyle birlikte dondurulacak kaynak revizyonunu ve geniş doğrulama kapılarını yönetir.
