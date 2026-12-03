# Dal, etiket ve release envanteri — 3 Aralık 2026

Karşılaştırmalar GitHub compare API ile yapıldı. "a/b" gösterimi şu anlama gelir: dal, karşılaştırılan referansın a commit ilerisinde, b commit gerisinde.

Depoda üç ayrı geçmiş var:

1. **Kod hattı.** `kaynak/*` ve `work/*` dalları, `arena/*`, `claude/*`.
2. **Belge hattı.** `ana`, `work/depo-duzeni-ajan-rehberi`, `work/lemmylevni-1.1.5-yamalar`. Kod hattıyla ortak atası yok.
3. **Arşiv.** `arsiv/tum-dallar-20261130` eski 153 dalı içerir; `paket-test-data` ve `work/lemmylevni-1.1.3-yamalar` tamamen bu arşivin içindedir.

## Dallar (18)

| Dal | Uç | `kaynak/1.1.7`'ye göre | Rol | Öneri |
|---|---|---|---|---|
| `ana` | `eca534c7` | ortak ata yok | Depo rehberi | Koru |
| `kaynak/1.1.7` | 1.1.7 release commit'i | 0/0 | Sabit 1.1.7 kaynağı | Koru |
| `work/lemmylevni-1.1.7` | `cc654188` | 0/0 | 1.1.7 geliştirme dalı (kapandı) | Koru |
| `kaynak/1.1.7.2` | `ea3f4cb3` | 30 önde | Sabit 1.1.7.2 kaynağı (taslak `lemmylevni-1.1.7.2` bu commit'i hedefler) | Koru |
| `work/lemmylevni-1.1.7.2` | `ea3f4cb3` | 30 önde | 1.1.7.2 geliştirme dalı (kapandı) | Koru |
| `kaynak/1.1.7.1` | `a3f52507` | 23 önde | Sabit 1.1.7.1 kaynağı (taslak release `lemmylevni-1.1.7.1` bu commit'i hedefler) | Koru |
| `work/lemmylevni-1.1.7.1` | `a3f52507` | 23 önde | 1.1.7.1 geliştirme dalı (kapandı; `kaynak/1.1.7.1` ile aynı commit) | Koru |
| `kaynak/1.1.6` | `401258c2` | 0/39 (atası) | Sabit kaynak | Koru |
| `kaynak/1.1.5` | `b885f390` | 0/90 (atası) | Sabit kaynak | Koru |
| `kaynak/1.1.4` | `e5013a88` | 0/103 (atası) | Sabit kaynak | Koru |
| `kaynak/1.1.3` | `89d2bd93` | 0/116 (atası) | Sabit kaynak | Koru |
| `arsiv/tum-dallar-20261130` | `43e1108e` | 862/116 | 153 eski dalın arşivi | Koru |
| `paket-test-data` | `678cdf17` | ortak ata yok; arşivin içinde (0/1295) | Paket test girdileri | Koru |
| `work/lemmylevni-1.1.4-yamalar` | `51b85523` | 13/116 | 13 yama yedeği commit'i (benzersiz) | Koru |
| `work/lemmylevni-1.1.6-yamalar` | `190f555a` | 22/90 | 22 yama yedeği ve CPU kanıtı commit'i (benzersiz) | Koru |
| `work/lemmylevni-1.1.5-yamalar` | `261dad23` | ortak ata yok; `ana`'ya göre 18/5 | 18 yama yedeği commit'i (benzersiz) | Koru |
| `work/lemmylevni-1.1.3-yamalar` | `6ed5ff95` | ortak ata yok; arşivin içinde (0/1222) | Yama geçmişi; `lemmylevni-1.1.3` etiketi bu commit'te | Koru (etiket bağımlılığı) |
| `work/depo-duzeni-ajan-rehberi` | `3afe973d` | belge hattı; `ana`'ya göre 5/0 | PR #10 | İçeriği bu düzenlemeye alındı. PR kapatılabilir, sonra dal silinebilir |
| `claude/1.1.6-a4-dogrulama` | `401258c2` | 0/39 | `kaynak/1.1.6` ile **aynı commit** | Silinmesi önerilir |
| `work/lemmylevni-1.1.5` | `b885f390` | 0/90 | `kaynak/1.1.5` ile **aynı commit** | Silinmesi önerilir |
| `work/lemmylevni-1.1.6` | `8d38652b` | 0/67 | `kaynak/1.1.6`'nın atası; benzersiz commit yok | Silinmesi önerilir |
| `arena/74e6c666-lemm-v1` | `c946e051` | 2/5 | Arena'nın 2 CI tanılama commit'i (kurucu geri alma envanteri) | Silinmesi önerilir. Kök neden 1.1.7'de düzeltildi; iki commit yalnız tanılama çıktısı |

### Silme durumu (3 Aralık 2026, öğleden sonra)

- **Onay:** Depo sahibi 5 dalın ve otomatik taslakların silinmesini onayladı.
- **Korunma:** Arena ve PR #10 dallarının uçları silmeden önce `arsiv/tum-dallar-20261130` dalına alındı (ours-merge `24a7f84a`; arşivin dosyaları değişmedi). Diğer üç dal tamamen `kaynak/*` dallarının içinde.
- **PR #10:** Açıklama yazılarak kapatıldı.
- **Engel:** Bu oturum dal ve release silemiyor; platform her iki yolu da reddetti. Silme işlemini depo sahibi yapar:
  1. Actions > "Depo temizligi (elle calistirilir)" > Run workflow
  2. `onay` alanına `SIL` yazılır.

  İş akışı her öğeyi silmeden önce yeniden doğrular:
  - dal ucu listedeki SHA olmalı ve korunduğu dalın içinde bulunmalı,
  - release hâlâ taslak olmalı ve etiketi listedekiyle aynı olmalı.
- **Listeler:**
  - `docs/arsiv/silinecek-dallar-20261203.tsv`
  - `docs/arsiv/silinecek-taslaklar-20261203.tsv`: 72 otomatik derleme taslağı. Bunların 61'inin hedef commit'i korunan dallarda bulunuyor.
  - `docs/arsiv/release-envanteri-20261203.tsv`: bütün release'ler, dosya adları, boyutları ve SHA-256 değerleri.
- **Korunanlar:** `lemmylevni-1.1.7` ve `lemmylevni-1.1.7.1` taslakları, 1.0/1.1/1.1.2 tarihsel paket taslakları ve yayımlanmış tüm sürümler.

### Silme önerisi (ilk liste)

Aşağıdaki dalların tamamı başka bir dalda bulunuyor ya da yalnız tanılama içeriyor. Uç SHA'ları kayıtlıdır; gerekirse `git push origin <sha>:refs/heads/<dal>` ile geri getirilebilir.

| Dal | Uç SHA |
|---|---|
| `claude/1.1.6-a4-dogrulama` | `401258c262274875673f86e016c39757b64eed04` |
| `work/lemmylevni-1.1.5` | `b885f390ef6a8266ad364555c2e809855eb46ef7` |
| `work/lemmylevni-1.1.6` | `8d38652b92adefd81e071dd0ccfa5e1cf4afb9db` |
| `arena/74e6c666-lemm-v1` | `c946e051` (tam SHA silmeden önce yazılacak) |
| `work/depo-duzeni-ajan-rehberi` | `3afe973d` (PR #10 kapatıldıktan sonra) |

## Etiket tutarsızlıkları

| Etiket | Bağlı commit | Olması gereken | Durum |
|---|---|---|---|
| `lemmylevni-1.1.3` | `6ed5ff95` (yama dalı) | `89d2bd93` (`kaynak/1.1.3`) | Yanlış |
| `lemmylevni-1.1.4` | `51b85523` (yama dalı) | `e5013a88` (`kaynak/1.1.4`) | Yanlış |
| `lemmylevni-1.1.5` | `b885f390` | `b885f390` | Doğru |
| `lemmylevni-1.1.6` | `eca534c7` (`ana` belge commit'i) | `401258c2` (`kaynak/1.1.6`) | Yanlış |
| `lemmylevni-1.1.7-rc1` | `ce9604b1` | | Aday |
| `lemmylevni-1.1.7-rc2` | `9fa01d06` | | Aday |
| `v1.5`, `v1.5.6` | eski hat | | Eski numaralandırma |

Etiketi taşımak, yayımlanmış bir referansı değiştirmek demektir. Önerim: taşımayın. Bu tablo ve README kaynak dalını gösteriyor.

## Release'ler

- **Yayımlanmış (8):** `v1.5`, `v1.5.6`, `lemmylevni-1.1.3`, `1.1.4`, `1.1.5`, `1.1.6`, `1.1.7-rc1`, `1.1.7-rc2`. Hepsi ön sürüm (pre-release).
- **Otomatik taslaklar (74):**

| Taslak türü | Adet |
|---|---|
| `derleme-<run>` (OptiScaler.dll derlemeleri) | 50 |
| `x86-<run>` | 11 |
| `mochi-<run>` | 8 |
| `mfg171-<run>` | 2 |
| `lemmylevni-1.1.2` (eski taslak) | 1 |
| Adsız eski taslak | 1 |
| `lemmylevni-1.1.7` (yayımlanmayı bekleyen final sürüm) | 1 |

- Taslaklar herkese görünmez. Derleme taslakları, CI artifact'lerine erişilemeyen oturumlarda DLL indirmek için oluşturulmuştu.
- Öneri: `lemmylevni-1.1.7` dışındaki taslakların silinmesi. Bunların içindeki ikili dosyalar kaynak dallarından yeniden derlenebilir. Silme işlemi onay gerektirir.
- 1.1.7-rc1 ve rc2 için öneri: final 1.1.7 yayımlandıktan sonra ön sürüm olarak kalsınlar ya da silinsinler; karar depo sahibinin.

## GitHub Actions

**1.1.7.1'de uygulananlar** (`work/lemmylevni-1.1.7.1` dalında):
- 8 ölü iş akışı kaldırıldı.
- `optiscaler.yml` yalnız `work/**` dallarında çalışıyor; workflow token'ı salt okunur. Yazma yetkisi yalnız taslak release işinde var. Her push'ta oluşan `derleme-*` taslakları kaldırıldı.
- mochi/x86 taslakları yalnız elle çalıştırmada oluşuyor. `mfg-fetch` yalnız elle çalışıyor.
- Birim testleri yalnız `work/**` dallarında çalışıyor.
- Aynı dalda yeni push eski çalışmayı iptal ediyor.
- Taslak release yalnız bütün Windows kurucu yolları ve kesinti testleri geçince oluşuyor.

Aşağıdaki tablo ilk denetimdir.

| İş akışı | Durum | Öneri |
|---|---|---|
| `optiscaler.yml` | Etkin. Ana derleme, 1.1.7 paketleme, Windows kurucu yolları ve taslak release | Yalnız `work/lemmylevni-1.1.7` dışındaki dallarda her derlemede `derleme-<run>` taslağı açıyor. Taslak üretimini isteğe bağlı yap. Workflow düzeyindeki `contents: write` yetkisini yalnız release adımına indir |
| `bridge-117.yml` | Etkin | Koru |
| `birim-testleri.yml`, `birim-testleri-116.yml` | Her dala her push'ta çalışıyor | Dal filtresi ekle (`work/*`, `kaynak/*`) |
| `fg-warp-157.yml`, `hlsl-check.yml`, `installer-test.yml`, `x86-proxy.yml`, `mochi-runtime.yml`, `mfg-fetch.yml`, `yayinla.yml` | Kısmen kullanılıyor | Koru; yetkileri gözden geçir |
| `fg-fps-20261115.yml`, `hotfix-155.yml`, `release-155.yml`, `release-156.yml`, `v236-nr-carrier-loader.yml`, `v236-nr-owned-submit.yml`, `v236-nr-present.yml`, `yayin.yml` | Ölü. Tetikleyici dalları yok ya da 1.5.x'e sabit | 1.1.8 dalında kaldırılması önerilir (git geçmişinde kalır) |

## Gelecekteki temizlik kuralı

Silmeden önce şunlar kontrol edilir:
- açık PR,
- CI referansı,
- çalışan ajan,
- release ve etiket bağımlılığı.

Dalın uç SHA'sı bu dosyaya yazılır. Depo sahibinin açık onayı olmadan silme yapılmaz.
