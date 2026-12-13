"""Build a single offline installer. Only the verified release supplies the model weights."""
import hashlib
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
standard = runpy.run_path(str(HERE.parent / 'lemmylevni-tam-paket.py'))
MODELS = standard['MODELS']
digest = standard['sha']
PRODUCT = '5339209cbff39002d64b65b4619927dd1cb41a628ed93db7b918581b6f2aff48'
PREVIOUS = 'f9e4912d40d09c6a3790011f2cfa93230d42a4e2464c08eb021a8202e0980ec9'
CORE = 'b53b7a662b23e8bf3f4f4ad698d8664f80003119533ff90c0ab1537dfcbc2101'
ARCHIVE = 'Lemmylevni-2.1.2-SDR-Tam-Test.zip'
BATCH = {'KUR.bat': 'Kur', 'GERI-AL.bat': 'Geri', 'KALDIR.bat': 'Kaldir'}


def check(cond, error):
    if not cond:
        raise ValueError(error)


def file_sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def manifest(hashes):
    return ''.join(f'{hashes[key].upper()} *{key}\n' for key in sorted(hashes)).encode()


def crlf(text):
    return text.replace('\r\n', '\n').replace('\n', '\r\n').encode('utf-8-sig')


def extract(folder, raw, wanted, extra, models):
    check(file_sha(raw) == wanted, f'Unexpected input {raw}')
    with ZipFile(raw) as z:
        z.extractall(folder)
    (folder / 'SHA256SUMS.txt').unlink()
    for key in MODELS:
        name = folder / key
        check(not name.exists(), key)
        name.write_bytes(models[key])
    for path in extra.rglob('*'):
        if path.is_file():
            target = folder / path.relative_to(extra)
            check(not target.exists(), target)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
    hashes = {p.relative_to(folder).as_posix(): file_sha(p) for p in folder.rglob('*') if p.is_file()}
    for key in standard['REQUIRED'] + standard['RUNTIME_FILES']:
        check(key in hashes or key == 'SHA256SUMS.txt', key)
    for key in hashes:
        check(not standard['FORBIDDEN'].search(key), key)
    check(sum(k.startswith('dlssnr-amd/shaders/frame-reuse/') and k.endswith('.spv') for k in hashes) == 32, 'Reuse')
    return hashes


def build(root):
    with ZipFile(root / 'onceki.zip') as z:
        models = {name: z.read(name) for name in MODELS}
    for name, data in models.items():
        check(digest(data) == MODELS[name], f'Model digest: {name}')
        print(name, len(data), digest(data), flush=True)
    old = root / 'old'
    pkg = root / 'stage/Paket'
    dist = 'dist/Lemmylevni-2.1.2.zip'
    prior = extract(old, root / 'prior' / dist, PREVIOUS, root / 'prior-open', models)
    previous_sums = manifest(prior)
    (old / 'SHA256SUMS.txt').write_bytes(previous_sums)
    hashes = extract(pkg, root / 'build' / dist, PRODUCT, root / 'open', models)
    del models
    check(hashes['OptiScaler.dll'] == CORE and b'LemmySDR v=1' in (pkg / 'OptiScaler.dll').read_bytes(), 'core')
    print('Standard core', CORE, flush=True)
    for key in list(hashes):
        if key.endswith(('.bat', '.ps1')) or key in ('OKU.md', 'README.md') or key.startswith('x86/kare-kaydi/'):
            (pkg / key).unlink()
            del hashes[key]
    ini = pkg / 'OptiScaler.ini'
    text = ini.read_text(encoding='utf-8-sig')
    check('LegacyFlowEngine=0\n' in text and text.count('[DlssNr]\n') == 1, 'FidelityFX defaults')
    switches = ['PassiveSdr', 'Dither', 'GuardTemporal', 'GuardShadow', 'GuardHalo', 'GuardFine']
    defaults = ''.join(f'Lemmy{k}=false\n' for k in switches)
    defaults += ''.join(f'Lemmy{k}=0.0\n' for k in ['ToneFidelity', 'ColourFidelity', 'HudGuard'])
    ini.write_bytes(text.replace('[DlssNr]\n', '[DlssNr]\n' + defaults).replace('\n', '\r\n').encode())
    hashes['OptiScaler.ini'] = file_sha(ini)
    sums = manifest(hashes)
    (pkg / 'Dosyalar.sha256').write_bytes(sums)
    (pkg / 'Eski.sha256').write_bytes(previous_sums)
    source = Path('lemmylevni/Kur.ps1').read_text(encoding='utf-8-sig')
    shared = source[source.index('function Sha256'):source.index('function KlasorSec')]
    shared += source[source.index('function IniYaz'):source.index('# NeuralHub v0.10.0-pre.1')]
    code = (HERE / 'Yonet.ps1').read_text(encoding='utf-8')
    code = code.replace('# @SharedFunctions@', shared).replace('@ManifestDigest@', digest(sums))
    code = code.replace('@LegacyDigest@', digest(previous_sums))
    (pkg / 'Yonet.ps1').write_bytes(crlf(code))
    (pkg.parent / 'TEST-OKU.txt').write_bytes(crlf((HERE / 'TEST-OKU.txt').read_text(encoding='utf-8')))
    for bat, action in BATCH.items():
        cmd = ('@echo off\r\nsetlocal\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -STA '
               f'-File "%~dp0Paket\\Yonet.ps1" -Islem {action} %*\r\nexit /b %errorlevel%\r\n')
        (pkg.parent / bat).write_bytes(cmd.encode('ascii'))
    out = root / ARCHIVE
    with ZipFile(out, 'w', ZIP_DEFLATED, compresslevel=3) as z:
        for f in sorted(pkg.parent.rglob('*')):
            if f.is_file():
                z.write(f, f.relative_to(pkg.parent).as_posix())
    with ZipFile(out) as z:
        names = z.namelist()
        check(len(names) == len(set(n.casefold() for n in names)), 'duplicate')
        check({n for n in names if '/' not in n} == set(BATCH) | {'TEST-OKU.txt'}, 'root files')
        check({n for n in names if n.lower().endswith(('.bat', '.ps1', '.cmd'))} ==
              set(BATCH) | {'Paket/Yonet.ps1'}, 'extra installers')
        check([k for k in names if k.lower().endswith('/optiscaler.dll')] == ['Paket/OptiScaler.dll'], 'core count')
        check(not any(any(bad in k.lower() for bad in ('kare-kaydi/', 'deneysel/', 'hareket/', 'arastirma/', 'hybrid/'))
                      for k in names), 'unwanted variants')
        target = root / 'test package'
        check(not target.exists(), 'dirty test folder')
        z.extractall(target)
        for key, expected in hashes.items():
            check(file_sha(target / 'Paket' / key) == expected, key)
        print('Verified full archive', len(names), out.name, out.stat().st_size, file_sha(out), flush=True)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
