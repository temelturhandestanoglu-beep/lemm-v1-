from pathlib import Path
import hashlib
import json
import shutil
import zipfile

ROOT = Path('/workspace/scratch/a6603569f7b9')
WORK = ROOT / 'release-work'
OUT = ROOT / 'delivery-v100'
STAGE = WORK / 'evidence-v100'
PACKAGE = Path('/workspace/library-files/lemmylevni-v100-a6603569f7b9')
ACCEPTED = PACKAGE / 'resume-01'

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')

receipt = json.loads((ACCEPTED / 'delivery/delivery-receipt.json').read_text())
review = json.loads((ROOT / 'reviews/v100-final-delivery-summary.json').read_text())
copy_receipt = json.loads((WORK / 'delivery-copy-verification.json').read_text())
assert review['passed'] and copy_receipt['passed']
assert receipt['archive']['sha256'] == copy_receipt['sha256'] == review['archive']['sha256']
archive = OUT / receipt['archive']['path']
assert archive.stat().st_size == receipt['archive']['bytes']
assert review['command_totals'] == {'commands': 104, 'exit_zero': 82, 'expected_rejections': 22}

identity = (
    '`Lemmylevni-1.0-NR-Dahil.zip` · **517.590.435 bayt** '
    f"(**{receipt['archive']['bytes'] / 1024**2:.2f} MiB**).\n\n"
    f"SHA-256: `{receipt['archive']['sha256']}`.\n\n"
    'Açılmış ürün envanteri **1.963 dosya / 859.811.391 bayt**. '
    'Kaynak, derlenen bileşenler ve kurucu aynı `caadef6a691b1e7758b3612127760f76db24d363` kimliğine bağlıdır. '
    'Kabul edilen OptiScaler.dll ürün metni `1.0 final`, sayısal ürün sürümü `1.0.0.0` olarak doğrulandı. '
    'Upstream dosya sürümü `10.0.0.1` korunmuştur.'
)
summary = '''| Doğrulama | Sonuç |
|---|---|
| Windows hedefli yerel çapraz derleme | 7/7 bileşen geçti |
| CPU, sanitizer ve yazılımsal Vulkan iş akışı | 42/42 grup geçti |
| PowerShell kaynak ayrıştırması | 16/16 geçti |
| Tam NR-Dahil kurulum matrisi | 34 vaka değerlendirildi: 30 uygulanabilir, aynı baytlı bileşenler için 4 N/A; 82 komut |
| x64 yaşam döngüsü | 9/9 komut geçti |
| x86 yaşam döngüsü | 5/5 komut geçti |
| Ayarları koruyan yükseltme, tekrar deneme ve geri alma | x64 4/4, x86 4/4 aşama geçti |
| Ayrı INT4 argüman kontrolü | Geçti |

Kurulum, onarım, kaldırma ve geri alma kapsamında **104 gerçek PowerShell komutu** çalıştı: **82 sıfır dönüş**, **22 beklenen ret**. Beklenen retler eksik, değiştirilmiş veya karışmış bileşenleri yazmadan önce durdurur; beklenmeyen hata yoktur. Dört N/A vaka çalıştırılmış ret gibi sayılmadı. 16 kaynak ayrıştırması ve ayrı INT4 kontrolü 104 sayısına dahil değildir.

Genel ana matris tarihsel 2.3.1 tabanını da sınar. **2.3.8.2 → 1.0 geçişi** ayrı x64/x86 yaşam döngüsü ve ayar testlerinde, son teslim edilen paketin sabit kimliğiyle doğrulandı. Ayar senaryosu 2.3.8.2 → 1.0 → 1.0 tekrar deneme → 2.3.8.2 geri alma sırasını geçti. Test edilen teslim NR-Dahil sürümüdür.

Kabul edilen son çalışma `resume-01/package-execution.json` ile kayıtlıdır. İlk paketleme işleminin yürütme oturumu tamamlanmadan erişilemez hale geldi; nedeni belirlenemedi. Kısmi kayıtlar tarihsel kanıtta saklandı ve başarılı toplamına katılmadı. Aynı değişmemiş kaynak, derleme ve hazırlanmış paket doğrulanarak tam kurulum matrisi, iki mimarinin yaşam döngüsü ve son arşivleme tamamlandı.

Bu komutlar **Linux üzerindeki PowerShell** ile çalıştı; Windows hedefli bileşenler yerel çapraz derlendi. CPU testleri ve yazılımsal Vulkan kontrolleri gerçek Windows oyunu veya fiziksel GPU çalışması olarak sunulmuyor. Son bağımsız incelemede kaynak, bileşen, kurucu, arşiv ve test makbuzlarında kritik ya da önemli tutarsızlık bulunmadı. Ayrıntılar `Lemmylevni-1.0-Dogrulama.zip` içindedir.'''

draft = (WORK / 'report-draft-v100.md').read_text()
assert draft.count('{{PACKAGE_IDENTITY}}') == 1 and draft.count('{{BUILD_SUMMARY}}') == 1
report = draft.replace('{{PACKAGE_IDENTITY}}', identity).replace('{{BUILD_SUMMARY}}', summary)
assert '{{' not in report
report_path = OUT / 'Lemmylevni-1.0-Surum-Raporu.md'
report_path.write_text(report)

added = []
def copy_evidence(source, relative):
    destination = STAGE / relative
    assert source.is_file() and not destination.exists(), str(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    added.append({'path': relative, 'original_path': str(source), 'bytes': destination.stat().st_size, 'sha256': digest(destination)})

for source in sorted((ACCEPTED / 'delivery').rglob('*')):
    if source.is_file() and source.suffix.lower() != '.zip':
        assert source.suffix.lower() in {'.json', '.log', '.ini'}, str(source)
        copy_evidence(source, 'current-1.0/package/' + str(source.relative_to(ACCEPTED / 'delivery')))
for name in ['package-execution.json', 'verify-existing-assembly.log', 'matrix.log', 'x64.log', 'x86.log', 'finalize.log']:
    copy_evidence(ACCEPTED / name, 'current-1.0/package/' + name)
for name in ['standard-assemble.log', 'nr-assemble.log', 'int4-arguments.log']:
    copy_evidence(PACKAGE / name, 'current-1.0/package/assembly/' + name)
for name in ['v100-final-delivery-review.md', 'v100-final-delivery-summary.json']:
    copy_evidence(ROOT / 'reviews' / name, 'current-1.0/delivery-review/' + name)
copy_evidence(WORK / 'delivery-copy-verification.json', 'current-1.0/package/delivery-copy-verification.json')
copy_evidence(report_path, 'Lemmylevni-1.0-Surum-Raporu.md')

for name in ['package-execution.json', 'package-execution-interruption.json', 'matrix.log']:
    copy_evidence(PACKAGE / name, 'development-history/package-interrupted/' + name)
copy_evidence(ACCEPTED / 'interruption-observation.json', 'development-history/package-interrupted/interruption-observation.json')
for parent, destination in [(PACKAGE, 'development-history/package-interrupted'), (ACCEPTED, 'current-1.0/package')]:
    shards = parent / 'installer-evidence-shards'
    for source in sorted(shards.glob('shard-*.log')):
        copy_evidence(source, destination + '/shards/' + source.name)
    for shard in sorted(shards.glob('shard-[0-9][0-9]')):
        if shard.is_dir():
            for source in sorted(shard.rglob('*')):
                if source.is_file() and source.suffix.lower() in {'.json', '.jsonl', '.log'}:
                    copy_evidence(source, destination + '/shards/' + str(source.relative_to(shards)))

write_json(STAGE / 'PACKAGE-EVIDENCE-INVENTORY.json', {'schema': 1, 'scope': 'Final package evidence additions; excludes this inventory', 'files': added})
(STAGE / 'README.md').write_text('''# Lemmylevni 1.0 — doğrulama arşivi

Ürün, kaynak ve kurucu: `caadef6a691b1e7758b3612127760f76db24d363`.

**Kabul edilen teslim:** `Lemmylevni-1.0-NR-Dahil.zip`, 517.590.435 bayt,
SHA-256 `530a5cc047f62800e7becc496bb2ee840de2e563da8a1779825ab08c9029d116`.

Önce `Lemmylevni-1.0-Surum-Raporu.md`, ardından
`current-1.0/delivery-review/v100-final-delivery-review.md` okunabilir.

## Tamamlanan kontroller

- 7/7 Windows hedefli bileşen, 42/42 CPU iş akışı grubu, 16/16 PowerShell ayrıştırması.
- Ana kurulum matrisi: 34 değerlendirilen vaka, 30 uygulanabilir ve 4 aynı baytlı N/A; 82 komut.
- x64 yaşam döngüsü: 9 komut; x86: 5 komut; ayar tekrar denemeleri: 4 + 4 komut.
- Toplam 104 PowerShell komutu: 82 sıfır dönüş, 22 beklenen yazma öncesi ret.
- 2.3.8.2 üzerine yükseltme ve geri alma ayrı x64/x86 kayıtlarında sabit önceki paketle doğrulandı.
  Genel ana matris ayrıca tarihsel 2.3.1 tabanını kullanır.

## Düzen

- `current-1.0/build/`: tamamlanmış derleme ve CPU alt kayıtları.
- `current-1.0/package/`: kabul edilen son kurulum matrisi, yaşam döngüleri, ayar kayıtları ve arşiv makbuzu.
- `current-1.0/delivery-review/`: bağımsız son teslim incelemesi.
- `inputs/`: kullanıcı girdilerinin envanteri ve önceki teslim kimliği.
- `development-history/`: önceki geliştirme adayları ve yarım kalan ilk paketleme kaydı; başarı toplamına katılmaz.
- `BUILD-EVIDENCE.md` ve `BUILD-INVENTORY.json`: daha önce dondurulmuş derleme kanıtı; sonraki paket eklerini kapsamaz.
- `PACKAGE-EVIDENCE-INVENTORY.json`: son eklerin özgün yol, bayt ve SHA-256 bilgileri.
- `EVIDENCE-INVENTORY.json`: bu arşivdeki bütün dosyaların, kendisi hariç, son envanteri.

Kayıtlar Linux çapraz derleme, CPU, yazılımsal Vulkan ve Linux PowerShell çalışmasına aittir.
Fiziksel GPU, Windows OS, oyun veya NeuralHub yürütmesi ve oyun içi performans ölçümü yapılmadı.
Kaynak kodu ve tam kaynak kurtarma zinciri özel GitHub kaydında tutulur; bu arşiv kanıt kayıtlarını içerir.
''')

entries = []
for p in sorted(STAGE.rglob('*')):
    if p.is_file():
        assert p.suffix.lower() not in {'.exe', '.dll', '.o', '.so', '.a', '.lib', '.bundle', '.cpp', '.h', '.hpp', '.py', '.ps1', '.sh', '.spv'}, str(p)
        entries.append({'path': str(p.relative_to(STAGE)), 'bytes': p.stat().st_size, 'sha256': digest(p)})
write_json(STAGE / 'EVIDENCE-INVENTORY.json', {'schema': 1, 'source_revision': receipt['source_revision'], 'file_count': len(entries), 'file_bytes': sum(x['bytes'] for x in entries), 'scope': 'All final evidence files excluding this inventory', 'files': entries})

evidence_zip = OUT / 'Lemmylevni-1.0-Dogrulama.zip'
assert not evidence_zip.exists()
with zipfile.ZipFile(evidence_zip, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for p in sorted(STAGE.rglob('*')):
        if p.is_file():
            z.write(p, arcname=str(Path('Lemmylevni-1.0-Dogrulama') / p.relative_to(STAGE)))
with zipfile.ZipFile(evidence_zip) as z:
    assert z.testzip() is None
    assert len(z.namelist()) == len(entries) + 1

artifacts = [
    {'filename': archive.name, 'path': str(archive), 'bytes': archive.stat().st_size, 'sha256': copy_receipt['sha256']},
    *({'filename': p.name, 'path': str(p), 'bytes': p.stat().st_size, 'sha256': digest(p)} for p in [report_path, evidence_zip]),
]
sha_path = OUT / 'Lemmylevni-1.0-SHA256.txt'
sha_path.write_text(''.join(f"{x['sha256']}  {x['filename']}\n" for x in artifacts))
artifacts.append({'filename': sha_path.name, 'path': str(sha_path), 'bytes': sha_path.stat().st_size, 'sha256': digest(sha_path)})
write_json(WORK / 'delivery-v100-artifacts.json', {'schema': 1, 'version': '1.0', 'source_revision': receipt['source_revision'], 'source_checkpoint_commit': 'd251bea341b3fd9a9fa430b736ff565be1aeb855', 'evidence_files': len(entries) + 1, 'artifacts': artifacts})
print(json.dumps({'passed': True, 'evidence_files': len(entries) + 1, 'artifacts': artifacts}, ensure_ascii=False, indent=2))
