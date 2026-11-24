# 2.3.8 doğrulama kanıtları

Bu dizinin kaynak manifesti ürün `3072792de3f665ee20d0474baef4022a019e1c75` kimliğini tanımlar. Kaynak kurtarma README.md içinde açıklanmıştır.

`delivery-receipt.json`, `final-build-summary.json`, `cpu-results.json` ve kurucu kabul kayıtları son ürünün ayrı kabul kanıtlarıdır. Ürün ZIP'i, 39 CPU grubunun çalıştırılan komutlarını ve günlüklerini de içerir.

## Geniş deneylerin metin arşivi

`validation-evidence-parts.json` ve `evidence-parts/` birlikte 1.766.309 baytlık `validation-evidence.tar.gz` arşivini oluşturur. SHA-256: `7a4d4231e9b0ef2f54489b74d2b2e2d42314d35b7755dd89487b1ec6b614a626`.

28 teknik rapor, 1.310 ham günlük ve toplam 1.916 mantıksal kanıt dosyası saklanır. 188 shader vakasının sonuçları, kuyruk/kılavuz/ACO stresleri, hata karşılaştırmaları, Anti-Lag 2 kısa grupları, bağımsız incelemeler ve 3072792 kaynak bağı dahildir. 64 benzer C++ tekrar yürütme dosyası kayıpsız temel+fark biçimindedir. Geri oluşturulan bütün dosyalar özgün SHA-256 değerleriyle doğrulanmıştır.

Geçmiş deneyler kendi kaynak kimliklerini korur. Bu arşiv bir fiziksel GPU, Windows oyun veya monitör ölçümü değildir. Deneysel ve başarısız ara sonuçlar başarılı sonuçlarla birlikte saklanır. Yeni ürün derlemesi ve son paket kurucu testleri yukarıdaki ayrı kabul kayıtlarında yer alır.

### Arşivi geri oluşturma

Bu dizinde Python 3 ile:

```python
import base64, hashlib, json
from pathlib import Path
m = json.loads(Path('validation-evidence-parts.json').read_text())
chunks = []
for row in m['parts']:
    encoded = Path(row['path']).read_bytes()
    assert hashlib.sha256(encoded).hexdigest() == row['encoded_sha256']
    block = base64.b64decode(encoded, validate=True)
    assert len(block) == row['bytes']
    assert hashlib.sha256(block).hexdigest() == row['sha256']
    chunks.append(block)
data = b''.join(chunks)
assert len(data) == m['bytes']
assert hashlib.sha256(data).hexdigest() == m['sha256']
Path(m['file']).write_bytes(data)
```

Arşivi yeni boş bir dizine açın. Açılmış dizindeki `restore-replays.py` dosyasını Python 3 ile çalıştırmak, kayıpsız saklanan 64 C++ kaynağını geri oluşturur. Tar üye listesi ve SHA-256 değerleri `validation-evidence-contents.json` içindedir.
