"""Collect the current committed Odak experiments, without game data or binaries."""
from pathlib import Path
import argparse,hashlib,json,subprocess,zipfile
from report import render
D=Path(__file__).resolve().parent
ROOT=D.parents[2]
prefix='arastirma/sade-v4/odak/'
workflow='.github/workflows/sade-v4-odak.yml'
def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT)
def digest(data):return hashlib.sha256(data).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    series=p.add_mutually_exclusive_group()
    series.add_argument('--merkez',action='store_true')
    series.add_argument('--akis',action='store_true')
    series.add_argument('--bant',action='store_true')
    series.add_argument('--duyarlilik',action='store_true')
    series.add_argument('--katki',action='store_true')
    series.add_argument('--kontrast',action='store_true')
    series.add_argument('--yon',action='store_true')
    series.add_argument('--ilk-kare',action='store_true')
    series.add_argument('--iki-eksen',action='store_true')
    series.add_argument('--cift-gecis',action='store_true')
    series.add_argument('--yuzey',action='store_true')
    series.add_argument('--tasima',action='store_true')
    series.add_argument('--destek',action='store_true')
    args=p.parse_args()
    dst=args.output.resolve()
    dst.mkdir(exist_ok=True,parents=True)
    assert not git('status','--porcelain','--',prefix,workflow)
    commit=git('rev-parse','HEAD').decode().strip()
    contents={}
    for path in git('ls-files','-z','--',prefix,workflow).decode().split(chr(0)):
        if path:
            assert path.startswith(prefix) or path==workflow
            contents[path]=(ROOT/path).read_bytes()
            assert git('show',commit+':'+path)==contents[path]
    header='Sade-V4-Odak.html'
    data=json.loads(contents[prefix+'evidence/all.json'])
    extra=json.loads(contents[prefix+'evidence/extended.json'])
    assert len(data)==37
    contents[header]=render(data,extra).encode()
    contents['BASLA.txt']=f"""Sade V4 3,00 • Odak araştırması
Önce Sade-V4-Odak.html dosyasını açın. Çevrimdışı çalışır.
Araştırma kaydı ve tekrar komutları arastirma/sade-v4/odak/README.md içinde.
Bu arşiv araştırma betiklerini ve sonuçları içerir. Oyun görüntülerini ve bağımlılıkları içermez.
Tam yeniden üretim için aşağıdaki depoda aynı kaydı açın. Sonuçları doğrulayan audit.py ve rapor
oluşturucusu oyun dosyası veya GPU gerektirmez. --require-clean ile ret beklenir.
https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/{commit}/arastirma/sade-v4/odak

git clone --single-branch --branch work/lemmylevni-2.1.19-sade-v4 https://github.com/temelturhandestanoglu-beep/lemm-v1-.git sade-deney
cd sade-deney
git switch --detach {commit}
python3 -B arastirma/sade-v4/odak/audit.py
python3 -B arastirma/sade-v4/odak/report.py Sade-V4-Odak.html
""".encode()
    if args.merkez or args.akis or args.bant or args.duyarlilik or args.katki or args.kontrast or args.destek or args.yon or args.tasima or args.yuzey or args.ilk_kare or args.cift_gecis or args.iki_eksen:
        if args.iki_eksen:
            from orchardreport import build
        elif args.cift_gecis:
            from boughreport import build
        elif args.ilk_kare:
            from gladereport import build
        elif args.yuzey:
            from crownreport import build
        elif args.tasima:
            from grovereport import build
        elif args.yon:
            from lockreport import build
        elif args.destek:
            from supportreport import build
        elif args.kontrast:
            from spectrumreport import build
        elif args.katki:
            from gapreport import build
        elif args.duyarlilik:
            from nullreport import build
        elif args.bant:
            from bandreport import build
        elif args.akis:
            from flowreport import build
        else:
            from jointreport import build
        contents.pop(header)
        header='Sade-V4-Tek-Katki.html' if args.katki else 'Sade-V4-Duyarlilik.html' if args.duyarlilik else 'Sade-V4-Bant.html' if args.bant else 'Sade-V4-Akis.html' if args.akis else 'Sade-V4-Merkez.html'
        if args.kontrast:header='Sade-V4-Kanal-Kontrasti.html'
        if args.destek:header='Sade-V4-Karsi-Katki.html'
        if args.iki_eksen:header='Sade-V4-Iki-Eksen.html'
        elif args.cift_gecis:header='Sade-V4-Cift-Gecis.html'
        elif args.ilk_kare:header='Sade-V4-Ilk-Kare.html'
        elif args.yuzey:header='Sade-V4-Yeni-Yuzey.html'
        if args.tasima:header='Sade-V4-Tasinan-Renk.html'
        if args.yon:header='Sade-V4-Renk-Yonu.html'
        contents[header]=build().encode()
        doc=contents['BASLA.txt'].decode().replace('Sade-V4-Odak.html',header).replace('Odak araştırması','Merkez ve renk tepkisi')
        doc=doc.replace('/report.py ','/jointreport.py ').replace('audit.py','tonalaudit.py')
        doc=doc.replace('oluşturucusu oyun dosyası veya GPU gerektirmez.', 'oluşturucusu için Python, NumPy, SciPy, Pillow ve tam kaynak ağacı gerekir.')
        if args.akis:
            doc=doc.replace('Merkez ve renk tepkisi','Yerel kestirim').replace('jointreport.py','flowreport.py').replace('tonalaudit.py','flowaudit.py')
        if args.bant:
            doc=doc.replace('Merkez ve renk tepkisi','Bant araştırması').replace('jointreport.py','bandreport.py').replace('tonalaudit.py','bandaudit.py')
        if args.duyarlilik:
            doc=doc.replace('Merkez ve renk tepkisi','Renk duyarlılığı').replace('jointreport.py','nullreport.py').replace('tonalaudit.py','nullaudit.py')
        if args.katki:
            doc=doc.replace('Merkez ve renk tepkisi','Tek katkı').replace('jointreport.py','gapreport.py').replace('tonalaudit.py','gapaudit.py')
        if args.kontrast:
            doc=doc.replace('Merkez ve renk tepkisi','Kanal kontrastı').replace('jointreport.py','spectrumreport.py').replace('tonalaudit.py','spectrumaudit.py')
        if args.destek:
            doc=doc.replace('Merkez ve renk tepkisi','Karşı katkı').replace('jointreport.py','supportreport.py').replace('tonalaudit.py','supportaudit.py')
            doc=doc.replace('odak/README.md','odak/SUPPORT-REPLAY.md')
        if args.yon:
            doc=doc.replace('Merkez ve renk tepkisi','Renk yönü').replace('jointreport.py','lockreport.py').replace('tonalaudit.py','lockaudit.py')
            doc=doc.replace('odak/README.md','odak/LOCK-REPLAY.md')
        if args.tasima:
            doc=doc.replace('Merkez ve renk tepkisi','Taşınan renk').replace('jointreport.py','grovereport.py').replace('tonalaudit.py','groveaudit.py')
            doc=doc.replace('odak/README.md','odak/GROVE-REPLAY.md')
        if args.yuzey:
            doc=doc.replace('Merkez ve renk tepkisi','Yeni yüzey').replace('jointreport.py','crownreport.py').replace('tonalaudit.py','crownaudit.py')
            doc=doc.replace('odak/README.md','odak/CROWN-REPLAY.md')
        if args.ilk_kare:
            doc=doc.replace('Merkez ve renk tepkisi','İlk kare').replace('jointreport.py','gladereport.py').replace('tonalaudit.py','gladeaudit.py')
            doc=doc.replace('odak/README.md','odak/GLADE-REPLAY.md')
        if args.cift_gecis:
            doc=doc.replace('Merkez ve renk tepkisi','Çift geçiş').replace('jointreport.py','boughreport.py').replace('tonalaudit.py','boughaudit.py')
            doc=doc.replace('odak/README.md','odak/BOUGH-REPLAY.md')
        if args.iki_eksen:
            doc=doc.replace('Merkez ve renk tepkisi','İki renk ekseni').replace('jointreport.py','orchardreport.py').replace('tonalaudit.py','orchardaudit.py')
            doc=doc.replace('odak/README.md','odak/ORCHARD-REPLAY.md')
        contents['BASLA.txt']=doc.encode()
    contents['SHA256SUMS']=''.join(f'{digest(v)}  {k}\n'for k,v in sorted(contents.items())).encode()
    (dst/header).write_bytes(contents[header])
    path=dst/(Path(header).stem+'-Deneyleri.zip')
    with zipfile.ZipFile(path,'w')as z:
        for key,val in sorted(contents.items()):
            z.writestr(zipfile.ZipInfo(key),val,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(path)as z:
        assert z.testzip() is None and sorted(z.namelist())==sorted(contents)
        for row in z.read('SHA256SUMS').decode().splitlines():
            sha,key=row.split('  ',1)
            assert sha==digest(z.read(key))
        assert z.read(header)==(dst/header).read_bytes()
    print(commit,len(contents),path.stat().st_size,digest(path.read_bytes()))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    main()
