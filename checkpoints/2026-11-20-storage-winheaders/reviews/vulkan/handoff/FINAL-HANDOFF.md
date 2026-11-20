# Vulkan FFX düzeltmesi — ikinci closure için teslim

İş dalı donduruldu; commit atılmadı. Yeni kaynak için bağımsız son onay henüz yoktur. Root, implementer turu bittikten sonra `/root/upstream_release_check/vulkan_query_review` ajanını tekrar başlatır.

- Worktree: `/workspace/scratch/6421d6e9d4e7/lemmylevni-vulkan-query`
- Dal: `stabilization/vulkan-query-20`
- Kaynak tabanı: `a7629f2a347b798b859a03c217f78bda9efd4131`
- On dosyanın kesin kimliği: `/workspace/scratch/6421d6e9d4e7/continuation20/vulkan-query-workflow/final-manifest.json`
- Manifest SHA-256: `2e3a7d6b3ca079e2f9bdcbf2de612e2fe36ecfbde0b42353aaea585b7deb66d9`
- Önceki closure: `/workspace/scratch/6421d6e9d4e7/continuation20/vulkan-query-review/FINAL-REVIEW-round1.md`
- Önceki identity: `/workspace/scratch/6421d6e9d4e7/continuation20/vulkan-query-review/final-review-identity-round1.json` — approved=false, tarihsel karar.

## Bu turdaki düzeltme

Root, beşinci üretim dosyası olarak Config.h'ta yalnız `constexpr bool has_volatile_value() const noexcept { return _volatile; }` erişimini onayladı. Ham Config.h karşılaştırması, taban kaynağa göre tek değişikliğin bu accessor ve boş satır olduğunu doğruladı. Alan, constructor, serialization veya sınıf yerleşimi değişmedi.

InitFFX, sorgudan önce etkin değerin volatile olup olmadığını kaydeder. Eski ID yeni katalogda bulununca, zaten volatile olan etkin değerin yeni index'i de volatile kalır. Non-volatile açık tercih normal atamayla yeni sayısal index'e taşınır. Aynı sayının kullanılması açık tercih kanıtı sayılmaz. Kullanıcının yeniden yaptığı gerçek `operator=` ataması volatile durumunu temizler; meşru yeni tercih kaydedilir.

Önceki snapshot→başarısız sorgu→retry, metadata-only menü, SDK/driver fallback, kesin efekt türü ve driver 0→2 save/reload davranışları 42 vakalık pakette korundu.

## RED → GREEN

| Kontrol | Sonuç |
|---|---|
| Üretim değişmeden yeni testler | Derleme 0; 39/42 PASS, 3 davranış FAIL. |
| İkinci Init + Save, missing ID | Kaydedilmiş 1 korunur. |
| İkinci Init + Save, invalid index | Kaydedilmiş 8 korunur. |
| Açık 0 → ID kaybı → volatile 0 → provider reorder | Etkin provider yeni index'e taşınır; kaydedilmiş açık 0/auto sınırı geçici fallback tarafından değiştirilmez. |
| Fallback sonrası açık kullanıcı ataması | Aynı sayısal 0 yeniden atanırsa sonraki index 1 eşlemesi açık ve kalıcı olur. |
| Son GREEN | 42/42 PASS, derleme 0; ASan/UBSan. RED/GREEN runner ve fixture hash'leri aynı. |
| Gerçek CustomOptional H026 regresyonu | Compile 0, run 0; çalışan değer / sonraki açılış tercihi ayrımı korunur. |
| Kaynak sınırı | Beş üretim + iki test + workflow + iki belge = on dosya. Git diff check temiz. Frozen a762 kaynak temiz. |

Son kanıt dizinleri `vulkan-query-provenance-red`, `vulkan-query-provenance-green`, `vulkan-query-provenance-h026` adlarını taşır. Önceki 30/30 upstream ve 2/2 effect-oracle sonuçları tarihsel kanıttır; bu tur tekrarlanmadı. Effect oracle ve iki query gövdesinin önceki kanıtla aynı olduğu doğrulandı. Tam birleşik gate çalıştırılmadı.

## Tarihsel kayıt ve reviewer görevi

Önceki FINAL review, identity, manifest, iki patch ve handoff round1 adlarıyla byte eşitliği kontrol edilerek korundu; `round1-history.json` hash eşlemesini içerir. Önceki incelemeyi yeniden yazmayın. Yeni `FINAL-REVIEW.md` ve `final-review-identity.json`, bu manifestteki **on dosyanın** hash'lerine dayanmalı. Kimlik JSON'u `reviewer`, `implementer`, `approved`, `source_base_revision`, `findings`, `files {relative_path: sha256}` alanlarını içerebilir.

Yeni closure özellikle önceki önemli volatile fallback bulgusunu ve üç yeni RED vakasını doğrulasın; bağımsız 42 vaka yeniden yürütülebilir. Config.h'ın yalnız salt okunur accessor eklediğini ve eşit sayısal değer kestirmesi kullanılmadığını denetlesin.

## Birleştirme ve sınırlar

Workflow bu dalda 12 run adımı; storage ile beklenen 13. Root, kabul edilen hash'lerden commit ve doğrusal entegrasyon yapıp birleşik committed kaynaktan temiz core/NR/host/proxy ve tam CPU gate'lerini yürütür. Yeni kaynak için henüz final review onayı veya tam gate PASS iddiası yoktur.

Sayısal INI sözleşmesi ve index 0'ın auto yazılması miras sınırı korunur. Süreçler arasında farklı katalog sırası için provider-ID garantisi verilmez. Gerçek Windows/GPU/vendor runtime doğrulaması, SDK/pin/private Daniel/host/model değişikliği yapılmadı.
