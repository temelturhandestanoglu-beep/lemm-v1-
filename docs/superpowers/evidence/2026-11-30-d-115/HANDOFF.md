# D — son dış entegrasyon teslimi

## Hazır girdiler

- `packaging/v115/` içindeki yalnız **üst düzey dosyalar** kaynak repoya entegre edilecek. `review-fix-evidence/` alt dizini hazırlık kanıtıdır; ürün kaynak kopyasına otomatik alınmayacak.
- `terminal115.json`: E1–E4 gerçek kararları ve 191 tarihsel dosyanın tam SHA-256 referansları. `template_only=false`; bu tarihsel terminal girdisidir, final ürün kabulü değildir.
- `proposal/docs/superpowers/evidence/2026-11-30-inherited-e2-115/ChatGPT-Devam-1.1.5-2.md`: kullanıcının devam belgesinin aynen kopyası. Bu dosya final D kaynak commit'ine alınmazsa miras kapısı kapanır.
- `final-source-context.json`: E4 tarihsel kararını, E5 revert'ünü ve ek field-cleanup bağlamını ayrı tutar. Cleanup commit kimliği aşağıdaki gerçek değerlerle tamamlandı; tarihsel E4 kararı değiştirilmedi.
- D sürüm testi root'un hazırladığı `/tmp/lemmylevni-115-current/d-version-prep/test_release_version115.py` dosyasıdır; buradaki final sözleşme gerçek yedi unittest kimliğini ve sıfır failure/error/skip koşulunu içerir.

## Sabitlenen kararlar

| Madde | Durum | Karar commit'i | Deneme | Tarihsel dosya |
| --- | --- | --- | --- | ---: |
| E1 | Kabul | `cb755caca94290c42fbb71cdf4caa08331b8bd82` | 1 | 4 |
| E2 | Devralınmış TAMAM | `9ae86940869b3f30f6a79b954d5558e576a3ef60` | Kayıtlı değil; null | 157 |
| E3 | Kabul | `e0ba3b38073de24c14d8be21e80f9623a3d79da5` | 2 | 20 |
| E4 | Kabul | `d83d98e1f842d57fac0558cc0d33992275ce7b66` | 1 | 10 |
| E5 | Geri alındı; paket dışı | Aday `2c0f3bcf97ff03763f65b6d6f23a6b64855c8596`, revert `352bdbeb45d2d97b4d0713a4aed2c7ffef1659f5` | 2 başarısız | Kabul envanterine girmez |

E5 her iki denemede 32/46, host UBSan 14 başarısız ve kapalı eşitlik 9/9 olarak kaydedildi. Exact adayın paketli `LifecycleFrame::softDeadline` alanına `std::min` üzerinden hizasız referans bağlaması düzeltilerek alternatif ürün oluşturulmadı. Revert ağacı, E4'ün `d8fab99289192a010777de9cad01fba1030da5f0` ağacıyla birebir eşit.

E2'nin null sayısı yalnız exact commit ve SHA-256 `0eaa670a8dcb8ec7872c8601d0d6806747fce5ba68652b492e00d1704950f47a` devam belgesine bağlı dar provenance kaydıyla kabul edilir. E1/E3/E4 için integer 1..2 şartı değişmedi. `e2-inheritance.patch` ve `e2-inheritance-schema.patch` minimal uygulandı; CPU koruma doğrulayıcı fonksiyonları değişmedi.

`integration.json.ready=true`, bütün sabit karar/argüman/sözleşme alanlarının dolduğunu ifade eder. Native, final CPU, installer veya arşiv kabulü anlamına gelmez. Final revision/tree yalnız temiz Git HEAD ve CLI girdisinden alınır. E3/E4 tarihsel üretim hashleri kendi karar commit'lerine aittir; son D kaynak hashleri olarak kullanılmaz.

## E5 hariç paket

`e5_included=false`; accepted/final_tests listesinde E5 yoktur. `omitted_items` gerçek başarısız denemeleri, gerekçeyi, candidate/revert kimliklerini ve eski reddetme kaydının blob hash'ini taşır. E4 final testinde `--without-dxgi-fence` zorunlu: Config alanı/read/write ve ölçüm suffix'i olmamalıdır. Paket adaptörü SharedFence varsayılanı eklemez. `experimental-instructions.md` içinde iş emrine göre yalnız E5 tablo satırı çıkarıldı; kalan bölümün baytları korunuyor.

Koruma tabanı `/workspace/library-files/lemmylevni-1.1.4-20261130/package` olarak sabitlendi. Beş bağımsız manifest/critical/runtime/transaction/Native pin'i tekrar eşleşti. 112/113 yükseltme senaryoları korunur; 114 yükseltme/rollback ile toplam 24 senaryo/102 gerçek işlem kapısı değişmedi.

CPU sonuçlarının `.json/.jsonl/.log/.out/.txt/.trace/.csv` dosyaları temizlemeden önce grup dışına korunur; büyük ham dosyalar kayıpsız gzip olur. Manifest receipt'e bağlıdır ve assembly aynı tam envanteri kopyalar. Payloadlar release-only; git'e küçük özet/hash kanıtı alınır. Native 9 tarif/349 çağrı/reused0 ve ürün/JSON/log koruması değişmedi.

## Son doğrulama

| Kontrol | Gerçek sonuç |
| --- | --- |
| D yardımcı testleri | 14/14 GREEN |
| Mevcut paket guard testleri | 27/27 GREEN |
| CPU iç kanıt koruması, CSV dahil | 4/4 GREEN; CSV kaybı önce RED gözlendi |
| E2 provenance, güncel gerçek dış evidence.py | 20/20 GREEN |
| E2 terminal JSONSchema, güncel gerçek dış şema | 26/26 GREEN |
| Gerçek terminal girdisi | Şema ve gerçek Git ancestor/history hash denetimleri geçti; 191 dosya |
| Gerçek E4 cleanup GREEN/logları | Final removed sözleşmesi geçti: 3 kaynak, 8 ortak kaynak, 8 compile/link, 15+15 legacy, 6 yeni, 15 eşitlik |
| Gerçek D 114 sürüm RED sonucu | 115 GREEN sözleşmesi tarafından reddedildi |

Son E4 cleanup result SHA-256: `a81757b0bc9a9e636d9091475f06dcaecd3d8078db96309944c4d5a468cf6a51`. Bu sonuç root'un `352bdbeb...` HEAD üzerinde yaptığı cleanup çalıştırmasıdır; final D commit'i üzerinde yeniden koşma zorunluluğunu kaldırmaz.

Ayrıntılar `evidence/final-integration/` altındadır. Sonuç JSON'larında gerçek final CPU/native/installer çalıştırması yapılmadığı açıkça yazılıdır. Kaynak repo/index/dallar bu hazırlıkta değiştirilmedi.

## Cleanup son kimliği

Root kaynak commit/tree ve 0009 yama baytlarını uzaktan doğruladı:

- Kaynak commit: `35333cc6eecccb3d3a2b33b0cb436d7687a34978`.
- Kaynak tree: `2a456e8e80c2f04c3706114baca543d2379fc09c`.
- 0009 yama SHA-256: `af563539b20281af59c665eb2576b31e22b39081cc17c6a1da507b75babffeda`.
- Yama dalı commit'i: `7eefcb970978f8b48651a5fa803e211f40291d25`.
- Cleanup CPU: **53/53**, **668.575 saniye**; hedef GREEN **15 eski + 6 yeni + 15 eşitlik**.

`final-source-context.json` artık tamamdır. Hedef GREEN'in gerçek çalıştırma HEAD'i `352bdbeb...` olarak korunur; sonradan oluşan cleanup commit'i onun yerine yazılmaz. Bu cleanup kabulü, D'nin son kaynak commit'inde zorunlu yeni final koşuları yerine geçmez.

## Root entegrasyon sırası

1. Doğrulanmış cleanup commit `35333cc6eecccb3d3a2b33b0cb436d7687a34978` üstünde D entegrasyonunu yap. Cleanup yaması `0009` tamam; D yaması `0010` olacak.
2. Üst düzey `packaging/v115` dosyalarını, devam belgesi kopyasını ve root'un D sürüm testini entegre et. `OptiScaler/resource.h` ile `tests/test_nr_build_contract164.py` 115 değişikliklerini tamamla.
3. Bütün D kaynak/test/paketleme değişikliklerini tek final kaynak commit'ine sabitle. Çalışma ağacı temiz, dal `work/lemmylevni-1.1.5`, kaynak yolu `/workspace/lemmylevni-src` kalır.
4. Bu tek HEAD üzerinde README sırası: CPU 53 → final E1–E4+D → native 9 → assemble → installer 24/102 → profil 32 → tam ZIP/normal kaynak ZIP.
5. Derleme sonrası kaynak commit'i oluşturma. Derleme damgası kaynak commit'ini içerdiğinden sonradan kaynak commit'i açmak kanıt/ürün bağını bozar. Son kanıtlar ve yayın dosyaları kaynak dışında kalır.
6. GitHub yayımlama ve diğer harici teslim root'un sonraki işi; bu taslak hiçbir uzak değişiklik yapmadı.
