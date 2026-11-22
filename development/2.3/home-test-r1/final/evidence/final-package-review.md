# Ev test paketi r1 — bağımsız son arşiv kontrolü

22 Kasım 2026. Sonuç: **PASS**. Açık Critical / Important / Minor bulgu: **0**.

İncelenen arşiv: `Lemmylevni-2.3-Ev-Test-Paketi-r1.zip`

- Boyut: **347.727.633 bayt**.
- SHA256: `c7bf8ebe08fb8252b82ad70739fba80c5411226ed8a86129732f85b2139d84f6`.
- Toplam üye: **2312**. Manifestte tanımlı **2311 dosyanın** boyutu ve SHA256
  değeri ayrı ayrı doğrulandı; kalan tek üye manifestin kendisi.
- Önceki sabit 2.3 ürün ZIP'indeki **2208 dosya**, yeni ZIP'in `Kurulum/`
  üyeleriyle iki açık ZIP stream'i üzerinden **byte byte aynı** bulundu.
  Karşılaştırılan özgün ürün içeriği: **628.028.573 bayt**.
- Her iki arşivin CRC kontrolü geçti. Üye adlarında tekrar, büyük/küçük harf
  çakışması, traversal, şifreli üye veya symlink bulunmadı.
- İki dış BAT dosyası beklenen komutlar ve CRLF byte'larıyla eşleşti.
- Üç PowerShell dosyası önceki bağımsız inceleme hashleriyle; toplam dokuz
  araç/doküman dosyası manifestte belirtilen son yardımcı Git commit'inin
  blob'larıyla eşleşti.

## Kaynak ve kapsam

Çalışan ürün kaynağı değişmedi:
`a0674f5098cbf20cd5b397abcad5d9c543c1c973`.

Son yardımcı/paketleme kaynağı:
`4c1922316a32ab3f2b43ae4963ad6f86e22816e2`.

Davranış testi yapılan `9a56219f2564172ea010b0f33fb216420ad074a9` ile son commit
arasındaki tek dosya farkı `EV-TEST-PLANI.md`. Beş çalıştırılabilir yardımcı,
test ve builder girdisinin iki commit'te aynı byte'ları taşıdığı bağımsız
doğrulandı. Davranış testleri yeniden çalıştırılmadı.

Son yönergeler ayrıca okundu. Alpha10'dan çıkarılan HDR/ReShade/RenoDX + NR
anahtarı, D3D11 renk parlaması ve aynı çözünürlükte pencere toparlanması satırları
**uygulanacak ayrı kullanıcı testleri** olarak yazılmış. Yeni engine/runtime
yaması, alınmış keyed-mutex değişikliği, ölçülmüş FPS kazancı veya tamamlanmış
fiziksel RX 9070 XT kabulü iddiası yok. NR modeli/çözünürlüğünü koruma ve mevcut
olmayan grafik eklentisini test için kurmama koşulları açık.

Alpha10 inceleme dosyalarının manifest ve son kaynak eşleme raporundaki hashleri
arşiv içeriğiyle eşleşiyor. Buradaki kontrol, upstream araştırmasını yeniden
yürütmek değil; teslimdeki karar, kaynak kimliği ve kabul sınırlarının tutarlılığıdır.

**Mühürlü ZIP değiştirilmedi.** Fiziksel GPU/oyun testi yapılmadı;
`stable_release_accepted=false` korunuyor. Windows PowerShell testlerinin
kanıtları bu son byte auditinden ayrı tutuluyor.

Makine kayıtları: `archive-audit.json`, `final-review.json`.
Denetleyici kaynak: `audit_bundle.py`. Hepsi teslim ZIP'inin dışında oluşturuldu.
