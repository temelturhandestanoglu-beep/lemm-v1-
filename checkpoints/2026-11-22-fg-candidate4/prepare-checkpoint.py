#!/usr/bin/env python3
"""Prepare a small, immutable GitHub checkpoint of a completed private delivery."""
import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

WORK = Path(__file__).resolve().parent
REPO = WORK / 'product'
OUT = WORK / 'checkpoint-final'
BASE = '7b63c219e046db6ba07d78cfc6395f727526dff4'


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    frozen = read(WORK / 'frozen-source.json')
    revision = frozen['revision']
    links = read(WORK / 'final-delivery-links.json')
    verification = read(WORK / 'build22/release-verification.json')
    independent = read(WORK / 'build22/independent-review.json')
    assert verification['passed'] and independent['passed']
    assert independent['source_revision'] == revision
    assert independent['critical_open'] == independent['important_open'] == 0
    assert subprocess.check_output(['git', '-C', str(REPO), 'rev-parse', 'HEAD']).decode().strip() == revision
    assert not subprocess.check_output(['git', '-C', str(REPO), 'status', '--porcelain=v1', '--untracked-files=all'])
    OUT.mkdir(exist_ok=False)
    bundle = OUT / 'source-delta.bundle'
    subprocess.run(['git', '-C', str(REPO), 'bundle', 'create', str(bundle), BASE + '..HEAD'], check=True)
    with (OUT / 'bundle-verification.log').open('wb') as stream:
        subprocess.run(['git', '-C', str(REPO), 'bundle', 'verify', str(bundle)], check=True,
                       stdout=stream, stderr=subprocess.STDOUT)
    heads = subprocess.check_output(['git', '-C', str(REPO), 'bundle', 'list-heads', str(bundle)])
    assert any(row.split()[0].decode() == revision for row in heads.splitlines())
    (OUT / 'bundle-heads.txt').write_bytes(heads)
    with (OUT / 'source-changes.patch').open('wb') as stream:
        subprocess.run(['git', '-C', str(REPO), 'diff', '--binary', BASE, revision], stdout=stream, check=True)
    copies = {
        'frozen-source.json': WORK / 'frozen-source.json',
        'delivery-links.json': WORK / 'final-delivery-links.json',
        'release-verification.json': WORK / 'build22/release-verification.json',
        'release-verification.md': WORK / 'build22/release-verification.md',
        'independent-review.json': WORK / 'build22/independent-review.json',
        'independent-review.md': WORK / 'build22/independent-review.md',
        'source-review.json': WORK / 'evidence/review-integrated.json',
        'source-review.md': WORK / 'evidence/review-integrated.md',
        'six-build-verification.json': WORK / 'build22/six-build-verification.json',
        'source-archive-verification.json': WORK / 'build22/source-archive/verification.json',
        'package-archive-verification.json': WORK / 'build22/package-archive-verification.json',
        'cpu-results.json': WORK / 'build22/cpu/results.json',
        'depth-shader-verification.json': WORK / 'build22/depth-shader/results.json',
        'prepare-checkpoint.py': Path(__file__),
    }
    for name, path in copies.items():
        assert path.is_file(), path
        shutil.copyfile(path, OUT / name)
    rows = []
    for role, label in [('main', 'Tam paket'), ('source', 'Tam çalışma kaynağı'),
                        ('evidence', 'Ham test kanıtları'), ('report', 'Türkçe doğrulama raporu'),
                        ('verification', 'Makine tarafından okunabilir teslim kaydı'),
                        ('checksums', 'SHA-256 listesi')]:
        item = links[role]
        assert item['url'].startswith('https://chatgpt.com/library?file_id=')
        local = Path(item['path'])
        assert local.is_file() and sha(local) == item['sha256'] and local.stat().st_size == item['bytes']
        rows.append(f"| [{label}]({item['url']}) | {item['bytes']} | `{item['sha256']}` |")
    readme = f"""# Lemmylevni 2.2.0 candidate.4 — NR/FG doğrulama ve teslim kaydı

Ürün kaynak commit'i: `{revision}`. Git ağacı: `{frozen['tree']}`.
Bu GitHub kontrol noktasının dış commit kimliği ürün kaynak kimliğinden ayrıdır.
Önceki candidate.3 (`{BASE}`), arşivleri ve bütün önceki 2.2 düzeltmeleri korunmuştur.

## İndirilebilir teslim

| Dosya | Bayt | SHA-256 |
| --- | ---: | --- |
""" + '\n'.join(rows) + f"""

## Kaynağı yeniden kurma

Tam-Kaynak ZIP'i bütün izlenen kaynak dosyalarını, bağımsız Git bundle'ını ve `restore.py` dosyasını içerir. Önceki bir paket gerekmez. Çevrimdışı geri yükleme, tam commit geçmişi, ağaç, bütün dosya içerikleri/kipleri ve strict fsck doğrulandı.

Buradaki `source-delta.bundle` daha küçük bir ek kontrol noktasıdır. Önkoşulu candidate.3 kaynak commit'i `{BASE}` olan bir Git deposudur; tek başına tam kaynak arşivinin yerine geçmez. `source-changes.patch`, bu tabandan son kaynağa olan ikili uyumlu farktır. Tam ürün kaynağı kimliği bundle içindedir; bu kontrol noktasının dış GitHub commit'ini ürün commit'i sanmayın.

## Kabul kapsamı

Bu performans turunda kullanılmayan derinlik yakalaması, native derinliğin yeniden açılması ve gereksiz istatistik işi, Daniel boşta tekrarlanan kapanış çağrıları ve kapatılan FSR özel zamanlama ayarının uygulanması düzeltildi. Önceki candidate.3 Vulkan/XeLL güvenlik düzeltmeleri ve özgün NeuralHub setup arşivi korunmuştur. Kontrollü işlem sayıları gerçek FPS veya gecikme ölçümü değildir; önceki BO2 yavaşlaması yeniden üretildi diye gösterilmez.

Altı Windows PE çapraz derlemesi, tam CPU iş akışı, gerçek candidate.3 → candidate.4 kurucu dosya işlemleri ve kaynak/paket kimlikleri ayrı kayıtlardadır. Son bağımsız incelemede açık kritik veya önemli bulgu yoktur. Candidate.2 ve candidate.3 teslimlerindeki eski matrisler bu yeni adayda yeniden çalıştırılmış sayılmaz.

Gerçek Windows oyunu, fiziksel GPU, özel Daniel host/model, gecikme, FPS, 1% low ve görüntü kalitesi bu teslimde çalıştırılmış veya ölçülmüş değildir. Candidate etiketi korunur; her oyunda kusursuz çalışma iddiası yoktur. Kapalı üçüncü taraf kaynakları veya kayıp özgün özel 2.1 deposunun tamamı elde edilmiş sayılmaz.
"""
    (OUT / 'README.md').write_text(readme, encoding='utf-8')
    records = []
    for path in sorted(OUT.iterdir()):
        data = path.read_bytes()
        records.append(dict(path=path.name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                            git_blob_sha1=hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()))
    (OUT / 'CHECKPOINT-MANIFEST.json').write_text(json.dumps(dict(source_revision=revision, files=records), ensure_ascii=False, indent=2) + '\n')
    payloads = []
    for path in sorted(OUT.iterdir()):
        data = path.read_bytes()
        payloads.append(dict(path='checkpoints/2026-11-22-fg-candidate4/' + path.name,
                             bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                             git_blob_sha1=hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest(),
                             content=base64.b64encode(data).decode(), encoding='base64'))
    (WORK / 'checkpoint-upload-payloads.json').write_text(json.dumps(payloads))
    print(json.dumps(dict(source_revision=revision, files=len(payloads), bytes=sum(p['bytes'] for p in payloads), out=str(OUT))))


if __name__ == '__main__':
    main()
