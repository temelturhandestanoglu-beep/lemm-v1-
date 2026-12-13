"""Build from a digest-pinned 2.1.2 SDR + Edge installer and this branch's standard x64 DLL."""
import os
import re
import runpy
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
sdr = runpy.run_path(str(HERE.parent/'sdr-full/build.py'))
check, sha, digest = (sdr[k] for k in ('check', 'file_sha', 'digest'))
BASE = 'b2df108a2922c9ddd528d9d9e3c03f88e235c79eac72caa47674f11a2ad5f49c'
NAME = 'Lemmylevni-2.1.3-Tam-Kurulum.zip'
BLOCKED = re.compile(r'(?i)(^|/)(daniel[^/]*|neuralhub[^/]*|dlssnr_amd_host|dlssnr_on_amd_weights.bin|(?:nv[^/]*|sl\.[^/]*|dlssnr_amd_pass[^/]*|version)\.dll)(/|$)')


def installer(sums, old):
    # Keep the previous manager's backup, recovery and validated file layout intact.
    source = Path('lemmylevni/Kur.ps1').read_text(encoding='utf-8-sig')
    shared = source[source.index('function Sha256'):source.index('function KlasorSec')]
    ini = source[source.index('function IniYaz'):source.index('# NeuralHub v0.10.0-pre.1')]
    code = (HERE.parent/'sdr-full/Yonet.ps1').read_text(encoding='utf-8')
    def patch(before, after):
        nonlocal code
        check(code.count(before)==1, 'manager changed '+before)
        code = code.replace(before, after)

    patch('    [string]$Exe,', """    [string]$Exe,
    [ValidateSet('ac','kapat')][string]$TestModu,""")
    patch('    $value = Read-Choice $ini', """    $test = $TestModu -eq 'ac'
    if (-not $Sessiz -and -not $TestModu) {
        do { $answer = (Read-Host 'Oyun içi test modu açılsın mı? (E/H) [Enter = H]').Trim() } while ($answer -notin @('','e','h'))
        $test = $answer -eq 'e'
    }
    $value = if ($test) { 'true' } else { Read-Choice $ini }
    if ($test) { Write-Host 'Kör test ve pasif SDR ölçümü açıldı. Oyun sırasında ayar değiştirmeyin.' }""")
    patch("    IniYaz $path 'DlssNr' ([ordered]@{ LemmyPassiveSdr=$value })",
          """    IniYaz $path 'DlssNr' ([ordered]@{ LemmyPassiveSdr=$value; LemmyGameTest=($test.ToString().ToLowerInvariant()) })
    if ($test -and $is32) {
        IniYaz $path 'DlssNr' ([ordered]@{ Enabled='true'; PresentWithoutUpscaler='true'; NrBackend='mochizuki' })
        IniYaz $path 'FrameGen' ([ordered]@{ Enabled='true'; FGInput='upscaler'; FGOutput='xefg' })
    }""")
    patch("        IniYaz $path 'Log' $log", """        if ($test) {
            $log['SingleFile']='true'
            $log['LogAsync']='false'
            $log['LogFileName']='OptiScaler.log'
            $log['LogLevel']='2'
        }
        IniYaz $path 'Log' $log""")
    patch('    $layout = Get-Layout (Read-Proxy $dir)',r"""    $layout = Get-Layout (Read-Proxy $dir)
    # Previous 2.1.2 transactions can own these files. Allow restoration only.
    foreach ($tail in @('amd_fidelityfx_dx12.dll','amd_fidelityfx_dx12.dll.sha256')) {
        $layout[$prefix+'OptiScaler\Daniel010\'+$tail]=$null
    }""")
    patch("        [IO.File]::WriteAllText((Join-Path $dir 'ok'),'2.1.2-SDR',$utf)", """        [IO.File]::WriteAllText((Join-Path $dir 'ok'),'2.1.3',$utf)
        $rec = [ordered]@{ version='2.1.3'; exe=$gameExe; arch=$arch; test=$test; passive=$value; id=[IO.Path]::GetFileName($dir) }
        [IO.File]::WriteAllText((Join-Path $base 'Kurulum.json'),($rec | ConvertTo-Json),$utf)""")
    patch('    $gameExe = Open-Game', """    Write-Host 'Lemmylevni 2.1.3' -ForegroundColor Cyan
    $gameExe = Open-Game""")
    patch('# @SharedFunctions@',shared+ini)
    patch('@ManifestDigest@',digest(sums))
    patch('@LegacyDigest@',digest(old))
    collect = (HERE/'Topla.ps1').read_text(encoding='utf-8').replace('# @IniTools@',ini)
    return sdr['crlf'](code),sdr['crlf'](collect)


def build(root):
    check(sha(root/'base.zip')==BASE,'baseline SHA')
    core = root/'core/OptiScaler.dll'
    data = core.read_bytes()
    check(sha(core)==os.environ['CORE_SHA'] and data[:2]==b'MZ','CI core SHA')
    check(all(b in data for b in [b'LemmyAdaptiveBlack',b'LemmyLightColour',b'LEMMY_SCENE_SDR',b'LemmySDR v=1',b'LemmyTest summary',b'LemmyTest checkpoint',b' edge_applied=',b'LemmyHUD',b'LemmyEdge active=1',b'2.1.3']), 'trial code absent')
    with ZipFile(root/'base.zip') as base:
        base.extractall(root/'today')
        original = {line.split(' *',1)[1]:line[:64].lower() for line in base.read('Paket/Dosyalar.sha256').decode().splitlines()}
        payload={}
        for key, expected in original.items():
            buf=base.read('Paket/'+key)
            check(digest(buf)==expected,key)
            if BLOCKED.search(key):
                print('Excluded',key,flush=True)
                continue
            payload[key]=buf
            if key.lower().endswith(('.dll','.exe','.bin')):
                print('Binary',key,len(buf),expected,flush=True)
        check(payload['OptiScaler.dll']!=data,'core not replaced')
        payload['OptiScaler.dll']=data
        for key, expected in sdr['MODELS'].items():
            check(digest(payload[key])==expected,key)
        check('MochizukiNrRuntime.dll' in payload,'runtime')
        ini=payload['OptiScaler.ini'].decode('utf-8-sig').replace('\r\n','\n')
        check('LegacyFlowEngine=0\n' in ini and 'LemmyPassiveSdr=false' in ini and 'LemmyGameTest' not in ini,'defaults')
        ini=ini.replace('[DlssNr]\n','[DlssNr]\nLemmyGameTest=false\nLemmyAdaptiveBlack=false\nLemmyLightColour=false\n')
        ini=re.sub(r'(?im)^(;.*Lemmylevni[^\n]*?)2\.1\.2',r'\g<1>2.1.3',ini)
        payload['OptiScaler.ini']=ini.replace('\n','\r\n').encode()
        sums=sdr['manifest']({key:digest(val) for key,val in payload.items()})
        old=base.read('Paket/Eski.sha256')
        manager,collect=installer(sums,old)
        files={'Paket/'+k:v for k,v in payload.items()}
        files.update({'Paket/Yonet.ps1':manager,'Paket/Topla.ps1':collect,
                      'Paket/Eski.sha256':old,'Paket/Dosyalar.sha256':sums})
        files.update({bat:base.read(bat) for bat in sdr['BATCH']})
        files['Test-Sonucunu-Topla.bat']=files['KUR.bat'].replace(b'Yonet.ps1" -Islem Kur',b'Topla.ps1"')
        check(b'Topla.ps1' in files['Test-Sonucunu-Topla.bat'],'collector entry')
        files['OKU.txt']=sdr['crlf']((HERE/'OKU.txt').read_text(encoding='utf-8'))
        files['TEST-NASIL-YAPILIR.txt']=sdr['crlf']((HERE/'TEST-NASIL-YAPILIR.txt').read_text(encoding='utf-8'))
    # The last tested 2.1.3 is the reference for everything except the DLL, base settings and docs.
    with ZipFile(root/'recent.zip') as recent:
        changed={k for k,v in files.items() if k not in recent.namelist() or recent.read(k)!=v}
        allowed={'OKU.txt','TEST-NASIL-YAPILIR.txt','Paket/OptiScaler.dll','Paket/OptiScaler.ini',
                 'Paket/Yonet.ps1','Paket/Dosyalar.sha256'}
        check(not (set(recent.namelist())-set(files)) and changed<=allowed,'unexpected package difference '+str(changed))
        print('CHANGED',sorted(changed),flush=True)
    out=root/NAME
    with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=3) as z:
        for k,v in sorted(files.items()):
            check(not BLOCKED.search(k) and not k.endswith('.py'),k)
            z.writestr(k,v)
    with ZipFile(out) as z:
        check(all(z.read(k)==v for k,v in files.items()),'round trip')
        check([k for k in files if k.lower().endswith('/optiscaler.dll')]==['Paket/OptiScaler.dll'],'core count')
        z.extractall(root/'test package')
    print('VERIFIED',NAME,len(files),'files',out.stat().st_size,sha(out),'core',sha(core),flush=True)


if __name__=='__main__':
    build(Path(sys.argv[1]))
