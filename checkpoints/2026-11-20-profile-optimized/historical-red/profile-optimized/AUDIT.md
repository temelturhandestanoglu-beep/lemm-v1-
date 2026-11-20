# Normal profillerde Optimized tercihi — sonraki görev sözleşmesi

## Durum ve kaynak

**Hata tek gerçek üretim akışıyla yeniden üretildi; düzeltme uygulanmadı.** Dondurulmuş kaynak ağacına dosya yazılmadı, test eklenmedi, commit veya uzak yazma yapılmadı. Bütün kanıtlar bu dizindedir.

- Repo: `/workspace/scratch/6421d6e9d4e7/lemmylevni-optimized-alias`
- Commit: `7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c`
- Git tree: `4b461b7fdaf33e1ca570855036d7604fad0df491`
- Önceden dondurulmuş 8560 dosyalık kaynak manifesti SHA-256: `ff9e8a3ddae5e61ce6efbdabb2767ddabdd0363f93e7387027fd8d9e7c90919b`
- Probu bağlayan mevcut fixture raporu SHA-256: `200f02d751d0e05409a5783e52970ca94154bc688058cd168ccec7b58a967ef6`
- Probun kullandığı 30 kaynak/fixture SHA-256 değeri `RESULT.json` içinde; her biri derlemeden önce doğrulandı. Bu 30 girdinin tamamı probda derlenen kod değildir; mevcut fixture raporunun kaynak bağını korur.

## Tek RED kanıtı

`reproduce.py`, mevcut `tests/test_mochizuki_model_alias20.py` üretim kodu çıkarıcısını dosya yazma/derleme sınırından önce kullanır. Gerçek `Capture`, `ReadOptions`, `Updates`, `SaveDocument`, `Serialize`, `Parse`, `Merge`, `Prepare`, `PersistNetwork`, `Write`, `Commit` ve geri alma akışı çalışır. Yeni bir parser veya persistence uygulaması yazılmadı.

Tek g++/C++20/UBSan derlemesi exit **0**; tek senaryo exit **17** verdi. 17 bu probun *beklenen regresyon* sonucudur; düzeltilmiş davranışın beklenen sonucu 0'dır. `RESULT.json` içindeki `reproduced=true` mevcut hatanın kanıtlandığını söyler, ürünün geçtiğini söylemez.

Başlangıç dosyası `Model = OpTiMiZeD ; user preference` içerir, açık `Optimized` anahtarı içermez. Profil kaydedilir, diskten parse edilir, normal profil adaptörüyle uygulanır ve kayıtlı geri alma hedefi aynı yoldan uygulanır.

| Gözlem | Başlangıç | Profil yüklendikten sonra | Geri alma sonrası |
|---|---:|---:|---:|
| Etkin ayarlardaki `optimizedWanted` | true | false | false |
| Gerçek çağırıcı seçim mantığının `network` değeri | 3 | 0 | 0 |
| Model ailesi | Old / 2 | Old / 2 | Old / 2 |

Save, parse, apply ve undo işlemlerinin tamamı başarı döndürür. Capture ve kaydedilen profil `Optimized` anahtarını taşımaz. Model metni kanonikleştirilince örtük tercih kaybolur. Geri alma belgesi de aynı eksik Capture çıktısından geldiği için tercihi geri getiremez.

**Sınır:** CPU üzerinde gerçek üretim fonksiyonları; mevcut kontrollü Win32 dosya/mutex/publication, LUT hazırlama, tek host alanı ve cihaz metadata fixture'ı. Model varlığı için küçük bir sentinel kullanılır; model ağırlığı değildir. `network=3` seçim mantığı sonucudur; gerçek optimize ağ/GPU/Windows oyunu çalıştırılmamıştır. Bu prob INT4/ACO senaryolarını veya bütün hata kollarını çalıştırmadı; aşağıdakiler bu kollar için uygulanacak sözleşmedir.

## Kaybın üretim yolundaki nedeni

1. `LemmylevniSettingsCore.h` gerçek INI parser'ı alias tercihlerini ve açık doğru/yanlış önceliğini zaten korur.
2. `LemmylevniControls.h::Options` bu tercihi temsil etmez. `ReadOptions` parser sonucundaki `optimizedWanted` değerini atar.
3. `Capture`, `Updates(options,nullptr)` kullanır; Model'i kanonik Old olarak alır, tercihi alamaz.
4. `MochizukiNamedProfiles.h::NetworkRules` anahtarı tanımaz. Sadece Capture'a anahtar eklemek yetmez: `Serialize` parse edip belge eşitliğini denetlediğinden allowlist dışı ekleme serileştirmeyi reddeder.
5. `Merge(previous,requested)` yalnızca istenen anahtarları ezer; eksik anahtar için önceki değeri korumaya zaten uygundur.
6. `Prepare`, birleştirilmiş Network metnini tekrar `ReadOptions` ile okur; host Original/INT4 seçimini ve mevcut model/LUT önkontrollerini uygular.
7. Normal `PersistNetwork` tam `Write(runtime)` yapar. Kanonik Model örtük alias tercihini ortadan kaldırır. `Commit` host/LUT değerlerini, ardından `ApplyDocument` undo belgesini günceller.

Karşılaştırmaya özel `ResultPresetAdapter` ayrı ve doğrudur: yalnızca yeni Capture ile Network haritasını karşılaştırır; dosya yazmaz. **Bu adaptör ve genel profil işlem sırası değiştirilmemeli.**

## Önerilen en küçük değişiklik: üç üretim dosyası

1. **`LemmylevniControls.h`:** `Options` sonuna `bool optimizedWanted = false` ekle. Mevcut alanların sırası ve varsayılanları korunsun.
2. **`LemmylevniControlsSettings.h`:** `ReadOptions` değeri gerçek parser'dan kopyalasın. Tam `Updates` her zaman kanonik `Optimized=1/0` üretsin. Kısmi `Updates`, tercih değiştiğinde **veya Model yazıldığında** açık anahtarı üretsin.
3. **`MochizukiNamedProfiles.h`:** `NetworkRules` listesine `Optimized` Boolean kuralı eklensin. `Schema=1`, kanonik Model allowlist'i, Merge ve uygulama sırası aynı kalsın.

**Model yazma koşulu gerekli:** alias kaynaklı true tercihi değişmeden Model değiştirilebilir. Sadece bool farkına bakılırsa alias kanonikleşir ve true yine kaybolur. Buna karşılık yalnızca warm-up/Fast gibi ilgisiz bir alan değiştiğinde Model ve Optimized yeniden yazılmamalı; mevcut alias yazımı korunmalı.

Repo taramasında bu `Options` tipi internal C++ kontrol/menü/backend yollarında; default oluşturma, kopyalama ve referansla kullanılıyor. Dış C API, export `.def`, byte serialization, `sizeof`/`offsetof` sözleşmesi veya konumsal dolu aggregate başlangıcı bulunmadı. Sona ekleme mevcut kaynak başlangıçlarını korur; bütün ilgili translation unit'ler yeniden derlenmeli. Bu, eski ve yeni object dosyalarını karıştırmaya yönelik ABI uyumluluğu iddiası değildir.

## Geriye uyumluluk ve varsayılanlar

- Eski Schema=1 profilde anahtar yoksa, mevcut Capture artık anahtarı taşıdığı için Merge güncel tercihi devralır. **Eksik anahtar false anlamına gelmez.**
- Yeni profilde açık false, güncel true değerini ezer. Alias ile açık false bulunan INI'de Capture false taşımalıdır. Kısmi yalnızca Optimized profili diğer değerleri korur.
- Profil Boolean değerleri mevcut katı sözleşmeyi izler: `0`, `1`, `true`, `false`. `auto`, bozuk değer veya yinelenen anahtar reddedilir. Runtime INI parser'ının daha geniş bool sözdizimini daraltma.
- Eski programın bilinmeyen anahtarı görmezden gelmesi Schema=1 okunabilirliğini korur; eski programa geri dönüşte Optimized tercihinin uygulanacağı garanti edilmez.
- `Options{}` yeni tercihi false başlatır. `ReadOptions` bunu parser sonucuyla değiştirir; boş INI'nın mevcut Old varsayılanı değişmez. `PageDefaults()` Old modeli seçer; yeni bool varsayılanıyla açık sayfa sıfırlaması Optimized=false üretir. Reset başarısızsa mevcut yerel seçim/host ayarları korunmalıdır. Bu reset davranışı testte açıkça sabitlenmeli; profil eksik-anahtar davranışıyla karıştırılmamalı.
- Tercih gerçek çalışan ağdan türetilmemeli. Small/Experimental altında true saklanabilir; INT4, ACO şartı, RDNA3 veya fallback tercihi temizlememeli. Mevcut INT4/model önkontrolleri ve runtime seçim koşulları korunmalı; sırf Optimized=true diye yeni bir model indirme/çalışma yolu zorlanmamalı.

## İşlem başarısızlığı ve geri alma sözleşmesi

Mevcut sıra korunsun: Capture → Merge → Serialize/Prepare → tam PersistNetwork → Commit → undo değişimi. Model/INT4/LUT hazırlama veya lock/read/stage/publish işlemi başarısız dönerse yayımlanmış INI, host/LUT durumu ve önceki undo hedefi değişmemeli. Staging alanlarının geçici değişmesi commit sayılmaz. Başarısız undo tekrar denenebilir hedefi korumalı.

Başarılı undo tercihi **anlamsal** olarak geri getirir; alias harfleri, yorumları veya Optimized anahtarının başlangıçtaki yokluğu için birebir geri döndürme sözü verilmez. Comparison adaptöründeki mevcut tam Network eşitliği yeni bool'u da kapsar; başka yerde yalnızca Optimized değişirse eski karşılaştırma isteği reddedilmelidir.

## Sonraki otomasyon çalışması için kabul sınırı

Önce bu tek RED'i yeni üretim koduna bağlayıp GREEN yap. Ardından yalnızca bu değişikliğin risklerini kapsayan gerçek fonksiyon testleri ekle: eski profil/eksik anahtar true ve false; açık false/true; kısmi Optimized; değişmeyen true ile Model yazılması; ilgisiz değişiklikte alias byte koruma; reset başarı/başarısızlık; INT4/ACO/RDNA3 altında tercih korunması; kritik prepare/publish hata kollarında host/LUT/undo değişmezliği; comparison Network bayatlık denetimi. Yeni alan nedeniyle tam yazıdaki anahtar sayısı beklentilerini güncelle, kontrolleri kaldırma.

Bağımsız salt-okuma incelemesi (`profile_contract_review`) aynı üç dosyalık yaklaşımı ve Model yazımı koşulunu doğruladı. Bu takip görevi kaynak düzeltmesi ve hedefli incelemesi tamamlanmadan ürün/final sürüm kanıtı sayılmamalıdır.
