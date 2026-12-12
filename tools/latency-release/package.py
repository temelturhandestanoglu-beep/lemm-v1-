from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile,ZIP_DEFLATED
import struct

def digest(b):
    return sha256(b).hexdigest().upper()

base=Path('base.zip')
assert digest(base.read_bytes())=='84C5B0CB6AFAF2713F7340CADF9A615F9A24FD9DF053E26780D619AD5E095C75'
out=Path('Lemmylevni-2.1.2-XeFG-E2-Tam-Kurulum.zip')
extras={}
for name in ['d3d9.dll','dxgi.dll','opengl32.dll','OptiScalerDx9Host.exe','OptiScaler.dll']:
    data=Path('bin',name).read_bytes()
    pe=struct.unpack_from('<I',data,60)[0]
    assert data[pe:pe+4]==b'PE\0\0'
    is64=name.startswith('OptiScaler')
    assert struct.unpack_from('<H',data,pe+4)[0]==(0x8664 if is64 else 0x14c)
    if is64: assert b'LemmyLatencyV1' in data
    extras['XeFG-E2/'+name]=data
with ZipFile(base) as z:
    kur=z.read('Kur.ps1').decode('utf-8-sig')
    def change(a,b):
        global kur
        assert kur.count(a)==1,a
        kur=kur.replace(a,b)
    change('$proxyKaynak = Join-Path $paket "x86\\$proxy"', '$proxyKaynak = Join-Path $paket "XeFG-E2\\$proxy"')
    change("Kopyala (Join-Path $paket 'x86\\OptiScalerDx9Host.exe')", "Kopyala (Join-Path $paket 'XeFG-E2\\OptiScalerDx9Host.exe')")
    change('Kopyala (Join-Path $paket \'OptiScaler.dll\') "$h\\OptiScaler.dll"', 'Kopyala (Join-Path $paket \'XeFG-E2\\OptiScaler.dll\') "$h\\OptiScaler.dll"')
    start=kur.index("$kayitDll = Join-Path")
    end=kur.index("Kopyala $proxyKaynak $proxy",start)
    kur=kur[:start]+"if ($KareKaydi) { Hata 'Kare kaydı için normal KUR.bat kullanın.' }\n"+kur[end:]
    start=kur.index("if ($makine -eq 0x8664) {")
    end=kur.index("# --- 32-bit:",start)
    kur=kur[:start]+"if ($makine -eq 0x8664) { Hata 'E2 yalnız 32 bit oyunlar içindir. KUR.bat kullanın.' }\n"+kur[end:]
    change('Yaz \'Lemmylevni 2.1.2 kurulumu', 'Yaz \'Lemmylevni 2.1.2 XeFG-E2 kurulumu')
    extras['XeFG-E2.ps1']=kur.encode('utf-8-sig')
    extras['DENEYSEL-KUR.bat']=b'@echo off\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0XeFG-E2.ps1" %*\r\nexit /b %errorlevel%\r\n'
    extras['XeFG-E2-OKU.md']=Path(__file__).with_name('OKU.md').read_bytes()
    extras["Ozet.ps1"]=Path(__file__).with_name("Ozet.ps1").read_text(encoding="utf-8").encode("utf-8-sig")
    extras["OZET.bat"]=b'@echo off\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Ozet.ps1" %*\r\npause\r\n'
    assert not set(extras).intersection(z.namelist())
    expected={n:digest(z.read(n)) for n in z.namelist() if n!='SHA256SUMS.txt'}
    expected.update({n:digest(data) for n,data in extras.items()})
    extras['SHA256SUMS.txt']=''.join(f'{expected[n]} *{n}\n' for n in sorted(expected)).encode()
    with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=3) as w:
        for n in z.namelist():
            if n!='SHA256SUMS.txt': w.writestr(n,z.read(n))
        for n,data in extras.items(): w.writestr(n,data)
with ZipFile(out) as w:
    assert len(w.namelist())==len(expected)+1
    for n,h in expected.items(): assert digest(w.read(n))==h,n
    w.extractall('pkg')
print(len(expected),'entries verified including every original payload')
Path('XeFG-E2-SHA256.txt').write_text(digest(out.read_bytes())+' *'+out.name+'\n')
