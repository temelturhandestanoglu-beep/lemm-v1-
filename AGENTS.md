# Lemmylevni — ajan çalışma protokolü

Bu depoda birden fazla yapay zekâ ajanı çalıştı. Birbirinin işini ezen push'lar oldu, kopya dallar açıldı, release'ler ve etiketler yanlış commit'lere bağlandı. Bu protokol bunları önlemek içindir. Depo sahibinin güncel iş emri bu dosyadan önceliklidir. Bu dosya PR #10'daki ajan rehberinin güncellenmiş hâlidir.

## 1. Başlamadan önce
1. `docs/PROJE-REHBERI.md` ve bu dosyayı oku.
2. Aşağıdakileri kaydet:
   - `git rev-parse HEAD`
   - `git branch --show-current`
   - `git status --short`
3. Dalın uzak ucunu kontrol et: `git fetch` ve ardından `git log HEAD..origin/<dal>`. Uzakta senin bilmediğin commit varsa dur. Başka bir ajan çalışıyor olabilir; depo sahibine sor.
4. Aynı dala aynı anda yalnız **bir** ajan yazar. Depo sahibi hangi ajanın hangi dalda çalıştığını belirler.

## 2. Dal kuralları
| Dal | Kim yazar | Kural |
|---|---|---|
| `ana` | Yalnız belge; sürüm sonunda | Kod yok. Force-push yok |
| `kaynak/<sürüm>` | Yayın anında bir kez | Yayımlanmış sürümün sabit kaynağı. Sonradan commit eklenmez |
| `work/<sürüm>` | O sürümün tek geliştirme dalı | Yeni sürüm, son `kaynak/<sürüm>` dalından açılır |
| `work/<sürüm>-<konu>` | Tek ajan | Kısa ömürlü; iş bitince ana geliştirme dalına alınır, sonra silinmesi önerilir |
| `work/<sürüm>-yamalar` | Kanıt yedeği | Yalnız ekleme yapılır; silinmez |
| `arsiv/*`, `paket-test-data` | Kimse | Salt okunur |

- Force-push, `git reset --hard origin` sonrası push ve geçmişi yeniden yazma yasaktır.
- Dal, etiket ve release silme işlemleri yalnız depo sahibinin açık onayıyla yapılır. Silinecek dalın uç SHA'sı önce `DAL-ENVANTERI.md` dosyasına yazılır.
- `audit/`, `checkpoint/`, `build/`, `ci/` adlı dal açılmaz. Kanıtlar dal içindeki `evidence/` klasörüne ya da release dosyasına konur.

## 3. Değişiklik disiplini
1. Önce kanıt: dosya, fonksiyon, satır ve mevcut davranış. Fonksiyon adından davranış çıkarma; çağıranları ve çağrılanları oku.
2. Kesin hata, olası risk ve bilinmeyen durumu ayır.
3. Test sırası: önce başarısız test (RED), sonra düzeltme, sonra başarılı test (GREEN). Mevcut testin beklentisini gevşeterek "geçirme".
4. Küçük, izole commit at. Commit mesajında ne değiştiğini ve neden değiştiğini yaz.
5. GPU senkronizasyonu (fence, kuyruk sahipliği, COM ömrü, kaynak durumu) değişikliklerinde her kareye bloklayıcı CPU beklemesi eklemek varsayılan çözüm değildir.
6. Yeni özellik varsayılan olarak kapalı gelir. Mevcut özellik (F5, ANR FG, XeMFG, Legacy profiller dahil) depo sahibinin onayı olmadan kaldırılmaz.
7. Lisans:
   - GPL kodu MIT lisanslı `third_party/mochizuki` içine taşınmaz.
   - TheAutomatic (PolyForm NC) kodu alınmaz.
   - Daniel yazılımına yama yapılmaz, tersine mühendislik uygulanmaz.
   - NVIDIA, ANR ve Daniel ikili dosyaları git deposuna eklenmez.

## 4. Test ve doğrulama dili
- CI testleri CPU, WARP veya lavapipe üzerinde çalışır. Bunlar fiziksel GPU ya da oyun testi **değildir** ve öyle yazılmaz.
- Oyunda denenmeyen bir şey "çalışıyor" diye işaretlenmez. Oyun kabul matrisini depo sahibi doldurur.
- Bir test geçmezse sürüm üretilmez.

## 4b. Hangi dal, hangi test, hangi paket (güncel)
- **Etkin dal:** Yok. 1.1.7.2 kapandı (`kaynak/1.1.7.2` = `work/lemmylevni-1.1.7.2` = `ea3f4cb3`). Sonraki sürüm `kaynak/1.1.7.2`'den yeni bir `work/<sürüm>` dalı olarak açılır. `optiscaler.yml` `release-draft` işi yalnız `refs/heads/work/lemmylevni-1.1.7.2` için çalışır ve taslağı `packaging/v117/verify-draft.py` ile geri indirip doğrular; yeni dalda bu koşul, sürüm adları, `resource.h` ve `assemble.py` `VERSION` birlikte güncellenir.
- **CI:** `.github/workflows/optiscaler.yml`, yalnız `work/**` dallarında çalışır. Sırasıyla:
  1. derleme
  2. paket mührü
  3. model sahipliği (RED/GREEN)
  4. 4 Windows kurucu yolu
  5. kesinti ve kurtarma testi
  6. her şey geçerse taslak release

  Ek iş akışları:
  - `bridge-117.yml`: x86 köprüleri ve odaklı CPU regresyonları (NR geçişi, Dynamic MFG, zamanlama özeti).
  - `birim-testleri*.yml`: geniş CPU testleri.
- **Sürüm numarası:** `OptiScaler/resource.h` (`VER_FORK_*`) ve `packaging/v117/assemble.py` (`VERSION`) birlikte değişir. Dört parçalı sürüm kullanılırsa runtime'ın `ProductVersionAccepted` fonksiyonu da onu kabul etmelidir (`tests/mochi_manifest116.cpp`).
- **Bir push yeni CI başlatır;** aynı dalda eski çalışma iptal edilir (concurrency). Gereksiz push yapma.

## 5. Sürüm akışı
1. Geliştirme `work/<sürüm>` dalında yapılır. CI bu dalda derler, paketi mühürler ve Windows kurucu yollarını çalıştırır.
2. Bütün işler geçince CI **taslak** release oluşturur. Yayımlamayı depo sahibi elle yapar.
3. Yayımlandıktan sonra `kaynak/<sürüm>` dalı o commit'te açılır ve `ana` belgeleri güncellenir.
4. Etiket, kaynak dalının ucundaki commit'e bağlanır. `ana` veya yama dalı commit'ine bağlanmaz.

## 6. Son rapor
Raporda şunlar bulunur:
- değişen dosyalar
- commit'ler
- geçen ve kalan testler
- kanıtın yeri (CI run ID'si)
- yapılmayan GPU ve oyun testleri
- açık riskler
