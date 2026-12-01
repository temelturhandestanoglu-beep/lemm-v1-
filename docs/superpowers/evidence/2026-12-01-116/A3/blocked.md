# A3 — YAPILMADI

A3.4, menü yardım metnini `##F5AutoFfx114` kimliğine bağlı olarak tarif ediyor (`task-9-brief.md:86`). `OptiScaler/dlssnr/DlssNr_Menu.cpp:943` satırında çalışma kopyası, kabul edilmiş HEAD ve sabit 1.1.5 nesnesinin üçünde de `##F5AutoFfx115` var. Üç arama da `##F5AutoFfx114` için boş döndü. Mevcut yardım metni aynı dosyanın 950–952. satırlarında. İş emrinin 5–6 ve 102. satırlarındaki eşleşme kuralı gereği A3'ün tamamı uygulamaya geçmeden durduruldu. A3.1'de açıkça yeni olarak istenen alan ve yardımcıların başlangıçta bulunması önkoşul değildi.

## Kaynak kimlikleri

| Durum | Commit | Ağaç |
| --- | --- | --- |
| Kabul edilmiş HEAD, `work/lemmylevni-1.1.6` | `f8af75fbb22d88e0218f23c06542033e60ddd8cf` | `0b8759dd90406f50ab1e9e48185343a15b9134d7` |
| Sabit 1.1.5 | `b885f390ef6a8266ad364555c2e809855eb46ef7` | `b937e4c86efee330409c3d29990e09e9afa860a1` |

Menü dosyasının Git blob kimliği çalışma kopyası ve iki nesne için `04da2e803182c490343a01883d81928283b4ef9a`. Çalışma kopyasının ve sabit 1.1.5 nesnesinden okunan içeriğin SHA-256 değeri `8192d10f768cf69819b03d186b6e5ea565347a0c62959b0afc0d7be6e3fbe3dc`.

## Komutlar ve sonuçlar

| Denetim | Gözlenen sonuç |
| --- | --- |
| `rg -nF '##F5AutoFfx114'` çalışma kopyası | Çıkış 1, 0 eşleşme |
| `git grep -nF '##F5AutoFfx114' HEAD` ve aynı arama sabit 1.1.5 nesnesinde | Her arama çıkış 1, 0 eşleşme |
| Çalışma kopyasında ve iki Git nesnesinde `##F5AutoFfx115` ve yardım metni araması | Çıkış 0, her kaynakta satır 943 ve 950 |
| `nl -ba` ile 938–954 aralığı | Çıkış 0, kutu ve yardım metninin yerleşimi kaydedildi |
| `git rev-parse`, `git hash-object` ve `sha256sum` | Çıkış 0, kaynak ve dosya kimlikleri yukarıdaki değerlerle eşleşti |
| `git status --porcelain=v1 --untracked-files=all` ve A3 yollarına yönelik `git diff --exit-code HEAD` | Çıkış 0, boş çıktı |
| `git check-ignore -v` | Çıkış 0, `task-9-report.md` yerel rapor kuralı kapsamında |

Ham önkoşul kanıtı `/tmp/lemmylevni116-evidence/A3/01-menu-precondition.log`. Kayıt 15 komut içeriyor. Üç arama beklenen eşleşmeme kodu 1, 12 komut kod 0 verdi. Kayıt boyutu 5.081 bayt, SHA-256 değeri `7dbf78a8192969d78a5fec7d9ee0619f0718bc21133042641f576029bd3e2187`.

## Test ve öz inceleme

- Üretim denemesi 0, değişen üretim dosyası 0, değişen test dosyası 0 ve yeni test dosyası 0. Değişen kaynak dosyası için hash kaydı yok.
- Çalıştırılan hedefli işlevsel test 0, RED 0, GREEN 0 ve kapalı eşitlik testi 0. Derleme, CPU grubu ve Windows, fiziksel GPU veya oyun testi bu görevde çalıştırılmadı. Test düzeneği veya sahte platform/SDK sınırı eklenmedi.
- A3.1–A3.5 işlev değişiklikleri bütünüyle beklemede. Mevcut menü kimliği ve yardım metni, `F5AutoFfx.h`, `PresentExperimental.h` ve `test_f5_auto_ffx115.py` için kaynak değişikliği yok. `test_f5_auto_ffx116.py` oluşturulmadı.
- Upstream kodu incelenmedi veya uyarlanmadı. `Ported-from` kaydı uygulanamaz. Commit, yama ve yayın işlemi yürütülmedi.
