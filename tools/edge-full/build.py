"""Replace only the standard DLL, checksum bindings and guide in the verified SDR draft."""
from pathlib import Path
import runpy
import sys
import os
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
sdr = runpy.run_path(str(HERE.parent / 'sdr-full/build.py'))
check, sha, digest = (sdr[k] for k in ('check','file_sha','digest'))
ARCHIVE = 'Lemmylevni-2.1.2-SDR-Hareket-Tam-Test.zip'
BASE = 'c59f18f19d0dfa140aef653373c720c32c0621b1b3010514f824b543354393b4'


def build(root):
    old = root/'base.zip'
    check(sha(old)==BASE,'SDR draft mismatch')
    dll = root/'build/x64/Release/a/OptiScaler.dll'
    new = dll.read_bytes()
    check(new[:2]==b'MZ' and b'LemmySDR v=1' in new and b'LemmyEdge active=1' in new,'wrong DLL')
    check(sha(dll)==os.environ['CORE_SHA'],'core digest mismatch')
    print('Verified standard core',sha(dll),flush=True)
    with ZipFile(old) as z:
        z.extractall(root/'today')
        models = {k:z.read('Paket/'+k) for k in sdr['MODELS']}
        for key,data in models.items():
            check(digest(data)==sdr['MODELS'][key],key)
            print('Model',key,len(data),digest(data),flush=True)
        prior = root/'old'
        files=sdr['extract'](prior,root/'prior/dist/Lemmylevni-2.1.2.zip',sdr['PREVIOUS'],root/'prior-open',models)
        (prior/'SHA256SUMS.txt').write_bytes(sdr['manifest'](files))
        check(sdr['manifest'](files)==z.read('Paket/Eski.sha256'),'old manifest')
        del models
        guide=(HERE/'TEST-OKU.txt').read_text(encoding='utf-8')
        check('2 – Aç' in guide and 'Kenar ve ters dönüş hareket düzeltmesi (deneysel)' in guide,'guide')
        check(digest(z.read('Paket/OptiScaler.dll'))==sdr['CORE']!=sha(dll),'original core mismatch')
        old_sums=z.read('Paket/Dosyalar.sha256')
        old_hash=sdr['CORE'].upper().encode()
        check(old_sums.count(old_hash)==1,'core manifest')
        sums=old_sums.replace(old_hash,sha(dll).upper().encode())
        manager=z.read('Paket/Yonet.ps1')
        check(manager.count(digest(old_sums).encode())==1,'installer binding')
        changes={'Paket/OptiScaler.dll':new,'Paket/Dosyalar.sha256':sums,
                 'Paket/Yonet.ps1':manager.replace(digest(old_sums).encode(),digest(sums).encode()),
                 'TEST-OKU.txt':sdr['crlf'](guide)}
        archive=root/'candidate.zip'
        with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=3) as dest:
            for name in z.namelist():
                dest.writestr(name,changes[name] if name in changes else z.read(name))
        with ZipFile(archive) as out:
            check(out.namelist()==z.namelist(),'file list changed')
            check({k for k in out.namelist() if k.endswith(('.bat','.ps1','.cmd'))}==
                  set(sdr['BATCH'])|{'Paket/Yonet.ps1'},'unexpected installers')
            check([k for k in out.namelist() if k.lower().endswith('optiscaler.dll')]==['Paket/OptiScaler.dll'],'variants')
            different={k for k in out.namelist() if out.read(k)!=z.read(k)}
            check(different==set(changes),'unexpected changes')
            print('PASS',len(out.namelist())-len(changes),'identical files including INI, models, host and BATs',flush=True)
            out.extractall(root/'test package')
    print('Candidate',ARCHIVE,archive.stat().st_size,sha(archive),flush=True)


if __name__=='__main__':
    build(Path(sys.argv[1]))
