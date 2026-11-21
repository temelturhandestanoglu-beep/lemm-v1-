# R7 kanıt araçları

Yerel commit `a84c050cdf53a5371c1d3dec38441a9859a35a56` yalnızca `ci/rendered-churn/restore_evidence.py`, `build_report.py` ve `test_evidence.py` dosyalarını ekledi. Önceki kaynaklar korunmuştur.

- Geri yükleyici, yalın taşıma veya GitHub zaman damgalı adım/job günlüğünü satır satır okur. Ham ve gzip uzunlukları ile SHA256 değerlerini, parçaların sınırlarını, dosya sonunu ve genel toplamı doğrular. Çıktıyı bütün dosyalar geçtikten sonra boş veya mevcut olmayan hedefe taşır. Dosya sınırı 512 MiB, toplam ham sınır 1 GiB.
- Rapor her iki Windows süreç kaydını, kaynak kimliklerini, derleme günlüğü/kayıt dosyalarının varlığını ve tüm PPM dosyalarını kontrol eder. Doğrulayıcıyı yeniden çalıştırır, saklanmış JSON ile karşılaştırır. İş süresi toplamlarını ayrıca ham grup olaylarından hesaplar. Süreklilik testinde ilk çevrimden sonraki grup işi en az 300 saniye olmalıdır.
- Türkçe tek HTML'de tam PPM verilerinin kayıpsız PNG karşılıkları, her çarpan için karşılaştırma seçicisi, her iki ham izden ayrı süre grafikleri, örnek/yıkım/boyut sayıları, olay sıraları, D3D12 ve DXGI tanı kapsamı, tam koşu/kaynak bağlantıları yer alır. JavaScript kapalıyken bütün çiftler görünür. Başlık WARP ve deterministik NGX koşullarını belirtir.
- `python -B ci/rendered-churn/test_evidence.py -v` beş testte geçti. Gerçek yayımlayıcıyla yapay araç verisinin bayt bayt geri yüklenmesi, bozuk veya eksik veri, yol/harf büyüklüğü çakışması, sıkıştırma sınırı ve ikinci gzip üyesi reddi sınandı. Rapor testinde 10 gömülü PNG, bir PNG’nin bütün RGB baytları, grafikte iki kez 40 grup, kaynak bağlantıları, seçici ve eksik/değiştirilmiş kanıtın reddi doğrulandı.
- Burada gerçek bir Windows koşusu veya ona ait rapor üretilmedi. Sayılar sadece geçici araç fikstürlerinin kontrolüdür. Yerel commit, ileride oluşacak GitHub koşusunun CI commit'i değildir.

Gerçek günlük geldikten sonra depo kökünde:

```sh
python -B ci/rendered-churn/restore_evidence.py --log JOB.log --out EVIDENCE
python -B ci/rendered-churn/build_report.py --evidence EVIDENCE --out report.html
```
