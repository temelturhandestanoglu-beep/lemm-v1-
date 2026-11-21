# Game simulation CI aktarımı incelemesi

`dcf9d46..66e2c10` aralığındaki altı CI dosyasını simülasyonun tasarım ve uygulama sözleşmesiyle karşılaştırdım. Düzeltmeleri `dfac7f6` ve `1505509` üzerinde yeniden kontrol ettim. İncelenen aktarımda açık bir engelleyici bulgu kalmadı. Windows üzerinde derleme, iki profilin yürütülmesi ve kanıtın GitHub üzerinden geri alınması bekliyor.

| Öncelik | Bulgu | Düzeltme ve doğrulama |
| --- | --- | --- |
| P1 | `freeze_payload.py` içindeki kaynak uzantısı listesi, native üreticinin `ranges/*.inl` dosyalarını reddediyordu. İlk gerçek dondurma bu dosyalarda duracaktı. | `dfac7f6` listeye `.inl` ekledi. İzole Git deposundaki örnek `present.inl` hem göreli hem mutlak çıkışla üretilip manifestte doğrulandı. |
| P1 | `freeze_payload.py` izlenmeyen dosyaları kontrol etmeden çalışma dizinindeki `native/prepare.py` betiğini çalıştırıyordu. `66e2c10` ağacı üreticiyi içermediği halde yerel bir Task 1 kopyasına dayalı kanıta bu commit yazılabilirdi. | `dfac7f6` üreticiyi ve yerel girdilerini seçilen commit'in Git blob'larından yeni bir geçici dizine çıkarıyor. Manifest kaynak blob kimliklerini, boyutlarını ve SHA-256 değerlerini kaydediyor. Düzeltilmiş sürümde izlenmeyen `ignored.h` örnek üreticiye ulaşmadı. |
| P1 | `workflow.yml.in` tek kanıt aktarımını 20 dakikalık işin sonuna bırakıyordu. İş süresi dolduğunda bitmiş smoke verisi de aktarılamayabilirdi. | `dfac7f6` smoke ve soak adımlarını sırasıyla 5 ve 8 dakika ile sınırladı. Smoke verisi soak başlamadan ayrı bir log kanalına aktarılıyor. Final aktarım kanalı iki profil için korunuyor. Native kaynak manifesti de kanıta açıkça kopyalanıyor. |
| P2 | İlk düzeltme üreticiyi geçici dizinden çalıştırınca göreli `--out` geçici dizine bağlanıp siliniyordu. Örnek depo mutlak yolda 0, `--out relout` ile 1 döndürdü. | `1505509` çıkış yolunu argümanlar ayrıştırıldıktan hemen sonra mutlaklaştırdı. Aynı örnek depo iki yol için de 0 döndürdü ve dört üretilmiş dosyanın tamamı manifestte yer aldı. |

## Doğrulama sınırı

- Native üreticinin seçtiği 18 sabit üretim girdisi Git nesnelerinden okunabildi. Toplam 314.942 baytın tamamı geçerli UTF-8 ve girdiler LF sonlu.
- Test edilen örnek, CI aktarımının kaynak hazırlama davranışını sınadı. Windows betiğinin gerçek MSVC/SDK seçimi, EXE kimliği, alt süreç çıkış kodları ve zaman sınırları native uygulama yürütülünce doğrulanır.
- Log aktarımı kanıtı içerik ve SHA üzerinden doğruluyor. CI kabulünde geri gelen `runner.json` içindeki commit ve koşu kimliğini GitHub iş kaydıyla, `payload-manifest.json` dosyasını denetleyicide dondurulan kopyayla eşleştirmek gerekir. Ayrı smoke kaydı ve geçerli aktarım makbuzu tek başına soak başarısını kanıtlamaz.
- Önceki aynı depo Windows işinde 885.513 baytlık çözülmüş log alınmış. Simülasyonun azami boyutta bir kanıtı aynı taşıyıcıdan geri alabileceği ölçülmedi. Gerçek koşuda tam final kaydı, iki yerel bağımsız doğrulama ve yeniden hash'lenmiş anlamsal bozulma reddi kabul ölçütleri olarak açık.
