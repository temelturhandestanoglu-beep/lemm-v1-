# Vulkan FFX düzeltmesi — son inceleme için teslim

İş dalı donduruldu; commit atılmadı. Son bağımsız inceleme henüz onaylanmadı. Root, implementer turu bittikten sonra `/root/upstream_release_check/vulkan_query_review` ajanını tekrar başlatır.

- Worktree: `/workspace/scratch/6421d6e9d4e7/lemmylevni-vulkan-query`
- Dal: `stabilization/vulkan-query-20`
- Kaynak tabanı: `a7629f2a347b798b859a03c217f78bda9efd4131`
- Dokuz dosyanın kesin kimliği: `/workspace/scratch/6421d6e9d4e7/continuation20/vulkan-query-workflow/final-manifest.json`
- Manifest SHA-256: `d879513b22405f99613583c4c61c947b9dc44e66df4b4269dd04e9da94e9f87a`
- Önceki inceleme: `/workspace/scratch/6421d6e9d4e7/continuation20/vulkan-query-review/REVIEW.md`

## Uygulanan dar düzeltmeler

1. `InitFFX`, canlı sorgudan önce son tam ID/ad kataloğunu alır. Başarısız/boş yenilemede onu geri koyar ve context oluşturmadan döner. Ters sıra ile yeniden deneme ve hata arasında yeni kullanıcı seçimi doğru ID'yi kullanır.
2. Açık, hâlâ mevcut ID eşlemesi normal atamayla yeni index'i kalıcı yapar. Gerçek `value_for_config → set_from_config` round-trip, `[driver] index 0 → [SDK1, SDK2, driver] index 2 → aynı tam katalogla yeni başlangıç` akışını ölçer. Unset/volatile varsayılan, missing-ID fallback ve ilk bounds clamp kuralları korunur.
3. Negatif menü driver keşfi genel spoof kapsamını tekrar tekrar açmaz. İlk provider yükleme/priming koruması korunur. Bu menüye özel bayrak canlı `InitFFX` sorgusunu engellemez.
4. SDK callback'i beklenen efekt türünü bire bir denetler. Çıkarılmış kodun iki ayrı kopyasında upscaler ve FG efektleri yanlış değere değiştirildi; iki kontrol de `wrong effect query` assertion'ıyla beklenen biçimde başarısız oldu. Üretim çalışma ağacı mutation deneyinde değişmedi.

## Kanıt

| Kontrol | Sonuç |
|---|---|
| İlk frozen a762 RED | Derleme 0; 7/34 PASS, 27 davranış FAIL; ilk kayıt korunuyor. |
| İlk uygulama GREEN | 34/34 PASS; ilk kayıt korunuyor. |
| İnceleme düzeltmesi RED | Derleme 0; 30/38 PASS, 8 davranış FAIL; ilk incelemenin üretim hash'leriyle eşleşiyor. |
| Son GREEN | Derleme 0; 38/38 PASS; ASan/UBSan; son runner, fixture ve üretim hash'leri eşleşiyor. |
| Mevcut upstream regresyonu | 30/30 PASS. |
| Efekt oracle mutation denetimi | 2/2 yanlış tür yakalandı; her mutation beklenen assertion ile exit 1. |
| Kaynak sınırı | Dört üretim dosyası + iki test + workflow + iki belge; `git diff --check` temiz. |
| Frozen kaynak | a762 HEAD, temiz; değiştirilmedi. |

## Reviewer görevi ve kimliği

Son manifestteki dokuz dosyanın hash'lerini çalışma ağacıyla eşleştirin. İlk önemli bulgu, iki minör bulgu ve root'un kalıcı index kararı için closure incelemesi yapın. Odaklı 38 vaka son hash'lerden bağımsız yeniden yürütülebilir. İlk rapor ve ilk manifestin üzerine yazmayın; örneğin `continuation20/vulkan-query-review/FINAL-REVIEW.md` ve `final-review-identity.json` oluşturun. Kimlik JSON'unda `reviewer`, `implementer`, `approved`, `source_base_revision`, `findings` ve `files {relative_path: sha256}` bulunması root'un commit öncesi byte eşleştirmesine yardımcı olur.

## Birleştirme ve sınırlar

Bu dalda workflow 12 run adımıdır; storage düzeltmesiyle doğrusal birleştirmede beklenen 13'tür. Root, kabul edilen hash'lerden ayrı commit oluşturur, storage üstüne cherry-pick eder ve birleşik committed kaynaktan temiz core/NR/host/proxy ile tam CPU gate'lerini yürütür. Bu alt görev bunların geçtiğini iddia etmez.

Kalıcı seçim mevcut sayısal INI sözleşmesidir. Süreçler arasında katalog sırası değişirse provider-ID garantisi verilmez; index 0'ın `auto` yazılması miras sınırı korunur. Gerçek Windows/GPU/vendor runtime kabulü yapılmadı. SDK/ABI, global cihaz ömrü/hook, ANR/Mochi pinleri ve özel Daniel/host/model dosyaları değiştirilmedi.
