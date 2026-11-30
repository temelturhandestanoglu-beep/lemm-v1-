# C2 — düzeltilmiş telemetri yaşam döngüsü kabulü

Durum: **TAMAM**. Kullanıcının yeni talimatı eski C2 yaşam döngüsünü açıkça değiştirdi: Start önceki Config değerini saklar, Config'i ve Recorder'ı açar; Finish açık Recorder'dan Native/Dx9Host anlık görüntülerini alıp özeti üretir, log/dosya yazımını bitirir, en son Config ve Recorder'ı önceki değere geri döndürür. Ölçüm sırasında gerçek menü Checkbox'ı kapatılırsa FG bilinmiyor olur; ölçüm sürer. Önceki bloke kayıt tarihsel olarak korunur.

## RED

Gerçek Measure.cpp başlangıçta yoktu: fixture yalnız API bildirimleriyle sentaks kontrolünü geçti, gerçek dosyayı derleme eksik API nedeniyle başarısız oldu. Bu aşamada 15 davranış vakası çalıştırılmış sayılmaz. Sayaç RED'inde gerçek üretim gövdeleri derlendi:42 vakada28 eksik-hook FAIL/14 kontrol PASS; eski karar ve log akışı42/42 korundu. Önceki gerçek Recorder yaşam döngüsü hatalarının kaydı ayrıca `../2026-11-30-c2-blocked/` altında durur.

## Kabul ve düzeltme

İlk adayın ölçüm/gerçek Recorder/gerçek ImGui testleri15/15, sayaç testleri42/42 geçti. Bağımsız eski legacy_mode_isolation testinde yeni açılı include yolu, yalnız repo köküyle derleyen fixture tarafından bulunamadı. Tek include, komşu FrameBundle gibi göreli `../../telemetry/LemmylevniMeasure.h` yapıldı; başarısız kayıt silinmedi.

Son kabul: ölçüm15/15, sayaç42/42; eski legacy_mode_isolation derlemesi/çalışması başarılı. İki başlangıç durumu, gerçek menünün açıp kapatması, Finish öncesi sampleCount=2, log ve dosyadan sonra restore, tek bitiş, kilit alınmayan kapalı Present,20000 aralık sınırı,9 sayaç farkı, gerçek dosya yolu/UTF-8 ve dosya hatasında loga dönüş doğrulandı. 600 aralık için ortalama57.1320836642, %1/%0.1 düşük10, takılma6, en uzun beş100ms. Görünen özet x.x biçimiyle57.1 yazar; ham ±0.01 doğrulaması gerçek Analyze üzerinden yapılır.

## Kaynak ve kapsam

Ölçüm algoritması gerçek CPP'den derlenir; Recorder ve bütün MfgTelemetryMenu gerçek kaynaklardır. ImGui'nin dört gerçek birimi CPU'da derlenir; OS yol/saat, Config depolaması, log çıkışı ve render sınırları test sınırlarıdır. Sayaç testleri gerçek AdmissionCounters/Record sırasını compiler instrumentation ile denetler; karar algoritması kopyalanmaz.

Log dosyası yolu aynı küçük helper'a çıkarıldı; Logger ve ölçüm aynı mevcut çözümlemeyi kullanır. Ölçüm dosyası/LastSummary talimattaki altı satırdır. Üretilen kare, akış süresi, pacing ve guide durumunun ek bağlamı normal loga ayrıca yazılır; bilinen olmayan metrikler uydurulmaz. Native/Dx9Host Recorder sonuçları mevcut kısa pencerenin bitiş anlık görüntüsüdür; bunlar bağımsız fiziksel ekran ölçümü değildir. Counter ve Present istatistiklerinin başlangıç/bitiş aralığı ayrıdır.

Bağımsız kod incelemesinde kritik/önemli kusur bulunmadı. Windows, fiziksel GPU, SDK veya oyun çalıştırılmadı. D aşamasında son temiz kaynakla tekrar doğrulama gerekir.
