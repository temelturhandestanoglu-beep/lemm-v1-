"""Package only synthetic paired RGB8 traces, research scripts and evidence for offline replay."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile,ZIP_DEFLATED
import subprocess
import sys
import shutil
import wallreader as r
import wallview

D=Path(__file__).resolve().parent
NOTES=('WALLCONTRAST-PLAN','WALLCONTRAST','WALLSPAN-PLAN','WALLSPAN','EARLYCONTRAST-PLAN','EARLYCONTRAST',
       'PATHLIMIT-PLAN','PATHLIMIT','CENTERLINE-PLAN','CENTERSTATS','PAIRWEIGHT-PLAN','PAIRWEIGHT-ERRATUM','WEIGHTSTATS','WALLREADER')
JOBS=('wallcapture','wallcontrast','wallspan','earlycapture','earlycontrast','pathlimit','centerline','centerstats','pairweight','weightstats')


def pack(output,folders,commit):
    if len(folders)!=5:raise ValueError('Beş kaynak klasörü gerekli')
    with TemporaryDirectory()as work:
        root=Path(work)
        for k,src in zip(r.ARMS,folders,strict=True):
            target=root/'samples'/k
            target.mkdir(parents=True)
            for net in r.NETS:shutil.copyfile(src/(net+'.bin'),target/(net+'.bin'))
        (root/'evidence').mkdir()
        for job in (*r.ARMS,'wallspan','pathlimit','responsecost'):
            rel=Path('evidence')/(job+'.json')
            shutil.copyfile(D/rel,root/rel)
        for script in ('wallreader.py','test_wallreader.py','wallview.py'):
            shutil.copyfile(D/script,root/script)
        (root/'research').mkdir()
        for k in JOBS:
            for pre in ('','test_'):
                name=pre+k+'.py'
                shutil.copyfile(D/name,root/'research'/name)
        shutil.copyfile(D/'responsecost.py',root/'research/responsecost.py')
        for k in NOTES:shutil.copyfile(D/(k+'.md'),root/(k+'.md'))
        (root/'BASLA.txt').write_text('''Sade V4 · 3,00 · Duvar deneyleri
Sade-V4-Duvar-24.html dosyasını tarayıcıda açın. Çevrimdışı çalışır.
Ölçümlerin sınırları WEIGHTSTATS.md ve WALLREADER.md içindedir.
Koşulları sonuçlar.csv içinde karşılaştırın.
Kayıtlar yapay sahnelerden alınmış ardışık RGB8 örnekleridir. Fiziksel ekran kartı ölçümü içermez.
Kaynak ağacı
https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/'''+commit+'/arastirma/sade-v4/odak\n',encoding='utf8')
        def replay(here):
            return subprocess.check_output([sys.executable,'-I','-B',str(here/'wallreader.py')],cwd=here)
        data=replay(root)
        (root/'sonuçlar.csv').write_bytes(data)
        report=wallview.build(data.decode('utf8'))
        (root/'Sade-V4-Duvar-24.html').write_text(report,encoding='utf8')
        files=sorted(v for v in root.rglob('*')if v.is_file())
        manifest=''.join(f'{r.digest(k.read_bytes())}  {k.relative_to(root).as_posix()}\n'for k in files)
        with ZipFile(output,'w',compression=ZIP_DEFLATED,compresslevel=6)as z:
            z.writestr('SHA256SUMS',manifest)
            for k in files:z.write(k,k.relative_to(root).as_posix())
        dest=root/'verify'
        with ZipFile(output)as z:
            if z.testzip()is not None:raise ValueError('CRC')
            z.extractall(dest)
        for row in manifest.splitlines():
            code,path=row.split('  ',1)
            r.checked((dest/path).read_bytes(),code)
        if replay(dest)!=data:raise ValueError('Tekrar eşleşmedi')
        print(len(files),len(data.splitlines())-1,r.digest(output.read_bytes()),output.stat().st_size)


if __name__=='__main__':
    if len(sys.argv)!=7:raise SystemExit('zip Orchard Wall Early Center Weighted')
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=D,text=True).strip()
    pack(Path(sys.argv[1]).resolve(),list(map(Path,sys.argv[2:])),head)
