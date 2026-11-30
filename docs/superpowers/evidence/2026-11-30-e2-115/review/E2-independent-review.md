# E2 bağımsız inceleme

**Karar: E2 kodunda yayımlamayı engelleyen bulgu yok. 53/53 CPU grubu tamamlanıp kaynakların değişmediği doğrulanırsa E2 commit/yama yayınına uygun.** İnceleme sırasında tam koşu sürüyordu; 53/53 sonucu bu raporla verilmiş değildir.

Taban: `cb755caca94290c42fbb71cdf4caa08331b8bd82`. Aday: bu HEAD üzerindeki commit edilmemiş çalışma ağacı. Bağlayıcı kaynaklar `E2-brief.md` ve `upload/ChatGPT-Devam-1.1.5.md`; yeniden tasarım önerilmedi. Depo, index ve HEAD değiştirilmedi. Yalnız bu inceleme dosyası yazıldı.

## Bulgular ve sınırlar

| Düzey | Dosya:satır | Sonuç |
|---|---|---|
| P0–P2 | E2 üretim farkının tamamı | Engelleyici hata veya bağlayıcı koddan sapma bulunmadı. |
| Düşük, kanıt sınırı | `tests/test_status_line114.py:201`, `tests/test_f5_auto_ffx115.py:123` | Eski dinamik durum satırı vakası `estimate.source=Ffx` girdisini ayrıca denemiyor. Yeni E2 sözleşmesi etkili FFX kaynak koşulunu kaynak metninden denetliyor. Üretim çağrısı verilen kodla aynı; bu, davranışsal durum satırı testinin kapsam sınırıdır, kod hatası değildir. |
| Bilgi, rapor doğruluğu | `tests/f5_auto_ffx115_present.cpp.in:60`, `OptiScaler/dlssnr/amd/PresentExperimental.h:1537` | Geçiş kaynaklı `ProviderReinit=1` ve `provider_history_resets=1`; toplam geçmiş sıfırlaması **7**, bunun **6** tanesi mevcut FFX ısınmasından. “Toplam geçmiş yalnız bir kez sıfırlandı” denmemeli. |
| Bekleyen kabul kapısı | `/tmp/lemmylevni-115-new/e2-cpu` | 53 grubun nihai sonucu inceleme anında yoktu. Ayrı tam koşu başlatılmadı. |

## Bağlayıcı kod uyumu

- `OptiScaler/dlssnr/amd/F5AutoFfx.h:1`: dosya, iş emrindeki C++ bloğuyla bayt düzeyinde aynı. 240 karar, 64 bit oran karşılaştırması, pencere sonunda sayaç temizliği, seçenek/motor değişiminde kilit temizliği korunuyor.
- `OptiScaler/Config.h:335`, `OptiScaler/Config.cpp:549` ve `:1893`: varsayılan 0, pozitif değerlerde 10–90 sınırı, sıfır/negatif değerde kapalı ve INI yazımı doğru yerde. `NrPresentWaitCapMs=100` değişmedi.
- `OptiScaler/dlssnr/amd/PresentExperimental.h:1477`: yardımcı doğrudan verilen kod. Üç kullanım `:1366`, `:1813`, `:2037`; `Observe` sayım koşulu ve konumu `:1512` doğru. Geçiş dalına ekstra reset, sağlayıcı işlemi veya yeni `HostProgress::Call` / `GuideProgress::Call` sarmalayıcısı eklenmemiş.
- `OptiScaler/dlssnr/DlssNr_Menu.cpp:942`: checkbox, 30 başlangıç değeri, 10–90 slider ve yardım metni E1 sliderlarının ardından aynı `engine==1` bloğunda.
- `OptiScaler/menu/menu_common.cpp:2926`: etiket etkili `estimate.source` üzerinden seçiliyor. `LemmylevniStatusLine.h` değişmemiş. `test_status_line114.py:250` zaten gerçek overlay bloğunu çıkarıyor; değiştirilmesi gereken sabit eski çağrı beklentisi bulunmadığı için bu dosyada yapay bir değişiklik gerekmiyor.
- `OptiScaler/telemetry/LemmylevniMeasure.h:10`: sayaç `Stall` sonrasında, `Count` öncesinde. Proje ve filters kaydı birer kez eklenmiş.

## RED/GREEN ve kapalı eşitlik kanıtı

**RED gerçek davranıştan geliyor.** `/tmp/lemmylevni-115-new/e2-red/result.json`: eski üretim Context'i başarıyla derlenmiş; 69 aday vakasının yalnız `e2-auto-240` vakası davranışsal olarak başarısız. 240 karar/120 ret sonrasında sayaç 0, 241. kare sağlayıcısı F5, `ProviderReinit=0`. Eksik başlık nedeniyle çalıştırılmayan 7 politika birimi çalışmış gibi sayılmamış. İncelemede kayıtlı RED ikilisi yeniden çalıştırıldı: aynı davranışla çıkış 1.

**İlk GREEN kaydı:** `/tmp/lemmylevni-115-new/e2-green-1/result.json` içinde 5/5 kaynak sözleşmesi, 7/7 politika birimi ve 69/69 aday güvenlik vakası geçiyor. İncelemede 7 birim ve açık geçiş vakası kayıtlı ikililerden yeniden çalıştırıldı; hepsi çıkış 0 verdi. 239. kararda sayaç 0, 240. kararda 1; 241. karede FFX ve tek `ProviderReinit`; izleyen 600 karede tekrar geçiş veya salınım yok.

**Kapalı eşitlik:** 50 özgün güvenlik vakası + 17 B1 vakası + 1000 karelik kapalı akış = **68/68**. Log dosyalarının baytları ve 136 kayıtlı SHA-256 değeri bağımsız olarak yeniden karşılaştırıldı. `b1-legacy` dizisi iki tarafta da `10111011101101111011101110111011`. Taban başlığı, belirtilen commit'in gerçek Git blobuyla aynı.

`tests/test_f5_auto_ffx115.py:225` çıktıları `read_bytes()` ile karşılaştırıyor; alan silme veya çıktı normalizasyonu yok. `tests/present_guide_safety_fixture.cpp.in:118` altında yalnız test Queue'sunun tanısal prefix süresi, iki ikili için aynı 1 ns sınır saatine bağlanmış. Üretim saati ve bekleme hesabı değişmemiş; standart eski koşu bu seçeneği etkinleştirmiyor.

Gerçek üretim çıkarımı da denetlendi: 34 çıkarılmış bölüm, önceden var olan denetlenebilir saat bağlaması hesaba katılarak kayıtlı bölümlerle aynı. Güncel fixture ve E2 eklentisinden bellekte yeniden oluşturulan C++ çeviri birimi GREEN'de derlenen dosyayla aynı; doldurulmamış üretim işareti yok. Üretim/bağımlılık dosyalarının güncel **19/19** SHA-256 değeri GREEN raporuyla eşleşiyor; taban karşılaştırmasının paylaşılan **10/10** bağımlılığı aynı.

Eski vaka listeleri tabanla aynı. Eski assertion/Require/require ifadeleri kaldırılmamış veya gevşetilmemiş. Diğer fixture farkları yeni Config alanı, gerçek durum/yardımcı çıkarımı, const uyumu ve log sınırı tanımıyla sınırlı. `git diff --check` çıkış 0.

## Bilerek istenmeyen davranış değişiklikleri

- Kayar pencere eklenmedi: verilen kod her 240 sayılan kararda pencereyi kapatıyor (`F5AutoFfx.h:33`).
- Karar 240 içinde sağlayıcı değiştirilmedi: sonraki karede mevcut hazırlık iptali, sağlayıcı imzası ve `ProviderReinit` yolu kullanılıyor (`PresentExperimental.h:1373`, `:1423`).
- Mevcut FFX ısınma resetleri bastırılmadı; bunu yapmak “geçiş anında başka bir şey yapma” talimatını aşardı.
- Sahne kesmesinde kilit/pencere sıfırlama veya Context dışına taşınan oturum kilidi eklenmedi; verilen durum modeli ve sayım koşulu aynen korundu.

## Yayımlama kararı

E2'nin üretim ve hedefli CPU kanıtı tutarlı. **Tam 53/53 kapısı tamamlandığında kod incelemesi açısından yayıma hazır.** Windows, gerçek GPU/sağlayıcı ve oyun testi yapılmadı. `LOG_WARN` CPU fixture'ında bastırıldığı için gerçek `OptiScaler.log` satırı çalışma zamanında doğrulanmış sayılmaz; metin ve çağrı konumu kaynakta denetlendi. Bu rapor E2 incelemesidir; tüm 1.1.5 paketinin doğrulaması değildir.
