"""Single project audit command. Runs checks and verifies evidence, never publishes."""
import argparse
import csv
import math
import signal
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
SCOPE = {1: 'Kullanıcı işlemleri ve durum geçişleri', 2: 'Kaynak ömrü ve hata enjeksiyonu',
         3: 'Karşı örnekler, uzun çalışma ve kurulum'}
# Phase, suite, required evidence in the program's actual stdout, behavior.
CASES = [
    (0,'audit_sequence','PASS source audit','Girdi kimliği, eksik, gecikmiş veya yinelenmiş bildirim'),
    (1,'menu_routes222','No-input draws 30720 unexpected mutations 0','Pasif çizim, rota seçimi ve ret'),
    (1,'menu_round222','64 cross/session round trips','Tercihleri diske kaydetme ve yeniden başlatma'),
    (1,'status222','50000 publications, 50000 reads','İki dilde etkin durum ve eski örnek'),
    (1,'skin222','PASS 1280 skin controls, automatic vs zero','Ten, otomatik güç ve eski ayarlar'),
    (1,'dx9_reset222','4628 checks, 0 failures','Köprü nesli, boyut değişimi ve yeniden bağlama'),
    (1,'foveation210','missing=0/141','İç grid ve model teslimi, iki yön'),
    (2,'nr_overlap222','PASS NR overlap: refreshed completed work, resets, migration, lifetime, duplicates, 1000 late lists','Bekleyen iş, ikinci değerlendirme, iptal'),
    (2,'memory213','PASS memory213: 100000 alternated cancel/drain/retire generations','Kaynak bırakma, hata ve aygıt kaybı'),
    (2,'boil_filter222','PASS BoilFilter source, 1000 queue submissions','Kuyruk, yükleme, sahiplik ve çit'),
    (2,'boil_pass222','PASS BoilPass: 100000 disabled calls','Hata sonrası yeniden kullanım ve iki filtre'),
    (2,'person222','PASS person: 100000 cached probes, 100000 off','İsteğe bağlı yardımcı, eksik dosya, maske'),
    (2,'age502','PASS #502: 80 traces, 40 submitted once, 40 cancelled','Gönderim ve iptal sırasında kaynak yaşı'),
    (3,'benchmark222','NR omitted=290 intervals=9000 confirmed=8711 usable=0','Seyrek kanıtla geçersiz ölçüm'),
    (3,'ghost503_runtime','PASS #503 x64 old/new jobs, actual model and fallback, temporal history, real depth, SR and Present','Model, hareket, derinlik ve geçmiş engelleri'),
    (3,'depth503','age=3 blend=0.468750','İki derinlik yönü, bilinmeyen durum'),
    (3,'reuse217','PASS reuse217: 57344 recordings, 2 uni modes','Gecikmiş kaynak ve iş kimliği'),
    (3,'../lab222/fps/test_measure','\nOK','Görüntüleme süreleri, üretim, GPU tamamlanması'),
]
QUICK = {'audit_sequence','nr_overlap222','ghost503_runtime','benchmark222'}
SEEDS = {1:221221, 2:222222, 3:223223}

# CASES also identifies historical receipts. Keep those strings unchanged and
# separately verify the complete final record and minimum number of records.
TERMINAL = {
    'menu_round222': (7, 'Seven provider overrides, independent pass values, three save cycles and shared strength rollback passed'),
    'status222': (1, 'PASS actual ImGui 308px, 100/175%, keyboard, TR/EN, 50000 publications, 50000 reads, status and saved overrides'),
    'skin222': (2, 'PASS 1280 skin controls, automatic vs zero, legacy, mask, overrides, SimpleIni reloads'),
    'dx9_reset222': (1, 'DX9 reset CPU: 4628 checks, 0 failures'),
    'foveation210': (23, 'AC4: 900 swaps, 135450 current frames retained; cancellation, replacement, errors and 13 fallback checks passed.'),
    'memory213': (7, 'PASS INT4 readback: 33554449 bytes covered, largest block 65536 bytes, three CNG failures'),
    'boil_pass222': (3, 'PASS BoilPass: 100000 disabled calls, SR/Present history, setting edits, submission, teardown, errors'),
    'person222': (6, 'PASS person: 100000 cached probes, 100000 off, missing/empty/unreadable, repair, activation, model and 6275 mask weights'),
    'age502': (1, 'PASS #502: 80 traces, 40 submitted once, 40 cancelled, 34 hypothetical record-age misses'),
    'benchmark222': (13, 'PASS same-frame gate, delayed answer, invalid HDR/crop, 0/50/100, drag, stale menu tickets'),
    'reuse217': (3, 'PASS reuse217: 57344 recordings, 2 uni modes, all 7 periods, 4K motion, crop/guide resets and failed jobs'),
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(['git', *args],cwd=ROOT,text=True).strip()


def selected(mode, phase):
    return [c for c in CASES if (c[1] in QUICK if mode=='hizli' else c[0] in (0,phase))]


def matrix(extra):
    check(type(extra) is int and 0 <= extra <= 3, 'invalid extra count')
    return [(phase, seed + i * 104729) for i in range(extra + 1) for phase, seed in SEEDS.items()]


def plan(sha, extra):
    return dict(sha=sha, extra=extra, folders=[f'tur-{p}-{s}' for p,s in matrix(extra)])


def validate_all(root, sha, expected=None):
    """Old three-folder receipts remain valid. New runs declare their plan before starting."""
    manifest = root/'plan.json'
    dirs = {f.name for f in root.iterdir() if f.is_dir() or f.name.startswith('tur-')}
    if manifest.exists():
        data = json.loads(manifest.read_text(encoding='utf8'))
        check(data == plan(sha, data['extra']), 'changed seed plan')
        if expected is None:
            expected = data['extra']
        check(expected == data['extra'], 'unexpected seed count')
    if expected is None:
        # Compatibility with the output of the original --ek command.
        expected = len(dirs) // len(SEEDS) - 1
    pairs = matrix(expected)
    check(dirs == set(plan(sha, expected)['folders']), 'missing or extra scope/seed')
    receipts = []
    for phase, seed in pairs:
        folder = root/f'tur-{phase}-{seed}'
        check(folder.is_dir() and not folder.is_symlink(), 'redirected receipt')
        check({f.name for f in folder.iterdir()} == {'result.json'} |
              {Path(c[1]).name+'.log' for c in selected('kapsamli',phase)}, 'unexpected evidence')
        check(all(f.is_file() and not f.is_symlink() for f in folder.iterdir()), 'redirected evidence')
        receipts.append(validate(folder, sha, 'kapsamli', phase, seed))
    check(len({r['workflow'] for r in receipts}) == 1, 'mixed runs')
    check(len({r['results'][0]['sha256'] for r in receipts}) == len(pairs), 'repeated sequence')
    return receipts


def validate(folder, sha, mode, phase, seed):
    data = json.loads((folder/'result.json').read_text(encoding='utf8'))
    check((data['sha'],data['mode'],data['phase'],data['seed'])==(sha,mode,phase,seed),'wrong receipt scope')
    check(data['platform']=='Linux' and data['compiler'] and data['python'],'toolchain')
    check(data['scope']==SCOPE[phase] and len(data['compiler'])>3 and re.match(r'3\.\d+\.',data['python']),
          'scope or tool versions')
    wanted = selected(mode,phase)
    check(len(data['results'])==len(wanted)>0,'incomplete inventory')
    for row, (_,name,expected,behavior) in zip(data['results'],wanted):
        check((row['name'],row['expected'],row['behavior'])==(name,expected,behavior),'wrong test')
        check(type(row['rc']) is int and row['rc']==0 and row['required'] is True and
              type(row['seconds']) in (int,float) and math.isfinite(row['seconds']) and row['seconds']>0,name)
        cmd=row['command']
        script=(ROOT/'tests/lemmylevni2'/(name+'.py')).resolve()
        check(len(cmd)==3 and re.fullmatch(r'(?:.*/)?python(?:3(?:\.\d+)?)?',cmd[0])
              and cmd[1:]==['-B',script.relative_to(ROOT).as_posix()]
              and row['source']==digest(script.read_bytes().replace(b'\r\n',b'\n')),name+' invocation')
        raw=(folder/(Path(name).name+'.log')).read_bytes()
        text=raw.decode('utf8','replace')
        check(digest(raw)==row['sha256'] and expected in text and row['result']=='pass' and
              raw.endswith(b'\n') and not re.search(r'(?im)^(?:(?:TIMEOUT|CANCELLED)\s*$|Traceback|FAIL(?:ED)?\b|SKIP(?:PED)?\b)|\bskipped=\d+|Ran 0 tests',text),name+' invalid log')
        lines = [s for s in text.splitlines() if s.strip()]
        if name in TERMINAL or name in ('nr_overlap222', 'ghost503_runtime'):
            minimum, final = TERMINAL.get(name, (1, expected))
            check(len(lines) >= minimum and lines[-1] == final and lines.count(final) == 1, name+' incomplete output')
        if name.endswith('/test_measure'):
            ran=re.findall(r'^Ran (\d+) tests in [0-9.]+s$',text,re.M)
            # unittest progress on stderr can surround diagnostics on stdout.
            # Require the literal ok in this test's own block, never a later test's.
            passed=re.findall(r'^test_(\w+) \(__main__\.Check\.test_\1\) \.\.\. '
                              r'(?:(?!test_|FAIL|ERROR|skip|expected failure|unexpected success|-{10})[^\n]+\n)*?ok$',text,re.M)
            methods=re.findall(r'^    def test_(\w+)\(self\):',script.read_text(encoding='utf8'),re.M)
            check(len(methods)>=13 and sorted(passed)==sorted(methods) and ran==[str(len(methods))]
                  and len(re.findall(r'^test_',text,re.M))==len(methods) and lines.count('OK')==1,name+' partial unittest run')
        if name=='depth503':
            check(text.count('age=0')==2 and re.fullmatch(r'DX11 normal \d+\.\d+ age=0 reverse \d+\.\d+ age=0 '
                                                         r'wrong \d+\.\d+ age=3 blend=0\.468750',lines[-1]),
                  'incomplete depth trials')
        if name=='menu_routes222':
            check(len(lines)>=29 and lines[-1]==f'LEMMY_AUDIT_SEED={seed} 4096 edits, total decision errors=0','missing menu edits')
        if name=='foveation210':
            check(f'grid audit seed={seed % 2**32}' in lines and 'grid regression failures=0' in lines and
                  all(f'missing=0/{n}' in lines for n in (137,141)) and
                  all(f'grid profiles={n} not_installed=0 missing=0' in lines for n in (624,192)),'grid trials')
        if name=='boil_filter222':
            # The Python source check can flush before or after the native
            # subprocesses. The last native check is always the tile replay.
            source='PASS BoilFilter source, 1000 queue submissions, delayed and rejected signals, ownership and surface checks'
            native='PASS 1404 full history groups, Filter neighborhood Load 2880 -> 396, E 640 -> 100 per 8x8 group'
            check(len(lines)>=35 and lines.count(source)==lines.count(native)==1 and
                  [s for s in lines if s!=source][-1]==native,'incomplete filter replay')
            mixed=re.findall(rf'^mixed seed={seed % 2**32} recorded=(\d+) repeated=(\d+) '
                             r'cancelled=(\d+) missed=(\d+) history=(\d+)$',text,re.M)
            check(len(mixed)==1 and f'filter chain seed={seed % 2**32}' in lines,'missing mixed trial')
            recorded,repeated,cancelled,missed,history=map(int,mixed[0])
            check(recorded+missed==4096 and 0<repeated<=3*recorded and 0<cancelled<recorded and
                  0<history<recorded and missed>0,'invalid mixed counts')
            check(all(f'discard={action} ready=1024/1024 signals=1024 mask_idle=0 stable_kept=1023' in lines
                      for action in ('Reset','Release')),
                  'missing discard trials')
        if name=='benchmark222':
            omitted={0:9001,100:8901,290:8711,301:8700,250:37,-1:9000,-2:9000,-3:9001,-4:9001}
            check(all(lines.count(f'NR omitted={n} intervals=9000 confirmed={count} usable={int(n==0)}')==1
                      for n,count in omitted.items()),'missing benchmark controls')
        if name=='audit_sequence':
            counts='valid=512 invalid=3584' if phase==3 else 'valid=64 invalid=448'
            check(lines[-1]==f'PASS source audit phase={phase} seed={seed} {counts}' and
                  text.count('PASS source audit')==1, 'wrong seed or zero trials')
    return data


def record(cmd, log, env, timeout=600):
    # Stream even when CI sends an interrupt. All descendants belong to this test.
    with log.open('xb') as out:
        proc = subprocess.Popen(cmd, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT,
                                env=env, start_new_session=True)
        try:
            return proc.wait(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as err:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            if isinstance(err, KeyboardInterrupt):
                out.write(b'\nCANCELLED\n')
                raise
            out.write(b'\nTIMEOUT\n')
            return 124


def summary(root, folders, failure):
    rows, findings = [], []
    for folder in folders:
        receipt = folder/'result.json'
        if not receipt.exists():
            continue
        data = json.loads(receipt.read_text(encoding='utf8'))
        for row in data['results']:
            key = f"{data['phase']}-{data['seed']}-{Path(row['name']).name}"
            rows.append([key,row['seconds'],row['rc'],row['result'],row['sha256']])
            if row['result'] != 'pass':
                findings.append(dict(id='TEST-'+key, cikis=row['rc'], neden='Zaman aşımı' if row['rc']==124 else 'Test veya kanıt hatası'))
    if failure:
        findings.append(dict(id='DENETIM-01', neden=failure))
    (root/'bulgular.json').write_text(json.dumps(findings,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    with (root/'sureler.csv').open('w',newline='',encoding='utf8') as f:
        csv.writer(f).writerows([['kimlik','saniye','cikis','sonuc','sha256'],*rows])
    status = 'Başarısız veya eksik' if findings else 'Geçti'
    text = [f'# Yazılım denetimi — {status}', '', f'{len(rows)} test çağrısı kaydedildi. Tekrarlar ek işlev kapsamı sayılmaz.',
            'Fiziksel ekran kartı ve oyun ölçülmedi.', '']
    text.extend(f"- {r['id']} — {r['neden']}" for r in findings)
    (root/'OZET.md').write_text('\n'.join(text)+'\n',encoding='utf8')


def execute(folder, mode, phase, seed):
    folder.mkdir(parents=True,exist_ok=False)
    sha=git('rev-parse','HEAD')
    check(not os.getenv('GITHUB_SHA') or os.getenv('GITHUB_SHA')==sha, 'unexpected runner SHA')
    check(platform.system()=='Linux','Linux with g++ required')
    env=dict(os.environ,LEMMY_AUDIT_SEED=str(seed),LEMMY_AUDIT_PHASE=str(phase))
    rows=[]
    report=dict(sha=sha,mode=mode,phase=phase,seed=seed,scope=SCOPE[phase],platform=platform.system(),
                python=sys.version,compiler=subprocess.check_output([env.get('CXX','g++'),'--version'],text=True).splitlines()[0],
                workflow=os.getenv('GITHUB_RUN_ID'),results=rows)
    for _,name,expected,behavior in selected(mode,phase):
        script=(ROOT/'tests/lemmylevni2'/(name+'.py')).resolve()
        cmd=[sys.executable,'-B',str(script.relative_to(ROOT))]
        start=time.monotonic()
        log=folder/(Path(name).name+'.log')
        rc=record(cmd,log,env)
        raw=log.read_bytes()
        ok=rc==0 and expected.encode() in raw
        rows.append(dict(name=name,expected=expected,behavior=behavior,command=cmd,
                         source=digest(script.read_bytes().replace(b'\r\n',b'\n')),required=True,rc=rc,
                         sha256=digest(raw),seconds=time.monotonic()-start,result='pass' if ok else 'fail'))
        (folder/'result.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
        print('PASS' if ok else 'FAIL',name,phase,seed,digest(raw),flush=True)
        if not ok:
            print(raw.decode('utf8','replace')[-1300:])
    check(sha==git('rev-parse','HEAD'),'source changed')
    validate(folder,sha,mode,phase,seed)
    print('Verified',len(rows),sha,folder,flush=True)


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('mode',choices=['hizli','kapsamli','tam','oturum','yayin'])
    cli.add_argument('logs',nargs='?',type=Path)
    cli.add_argument('--sha',help='oturum için beklenen ürün kaydı')
    cli.add_argument('--tur',type=int,choices=SCOPE)
    cli.add_argument('--seed',type=int)
    cli.add_argument('--ek',type=int,choices=[0,1,2,3],default=0)
    cli.add_argument('--out',type=Path)
    cli.add_argument('--run',type=int)
    cli.add_argument('--lab',type=int)
    cli.add_argument('--zip',type=Path)
    cli.add_argument('--reviews',type=Path)
    args=cli.parse_args()
    out=(args.out or Path(tempfile.mkdtemp(prefix='lemm-audit-'))).resolve()
    if args.mode=='oturum':
        check(args.logs and args.logs.is_dir(),'oturum için günlük dizini gerekli')
        extra=['--sha',args.sha] if args.sha else []
        return subprocess.run([sys.executable,'-IB',ROOT/'tools/oturum222.py',args.logs,'--out',out,*extra]).returncode
    check(args.logs is None and not args.sha,'unexpected argument')
    if args.mode=='yayin':
        check(all((args.run,args.lab,args.zip,args.reviews)) and not (args.ek or args.tur or args.seed is not None),
              'yayin requires --run, --lab, --zip and --reviews')
        sys.path.insert(0,str(ROOT/'tools'))
        import yayin_kanit
        return yayin_kanit.verify(out,args.run,args.lab,args.zip.resolve(),args.reviews.resolve())
    full = args.mode=='tam'
    if full:
        check(args.seed is None and args.tur is None and not args.ek, 'tam uses the pinned 12 directories')
        args.mode, args.ek = 'kapsamli', 3
    complete = args.mode=='kapsamli' and args.tur is None and args.seed is None
    # Keep the original single-seed release artifact layout byte-for-byte compatible.
    report = args.mode=='hizli' or args.ek or not os.getenv('GITHUB_ACTIONS')
    out.mkdir(parents=True,exist_ok=True)
    folders = []
    error = None
    if complete and args.ek:
        with (out/'plan.json').open('x',encoding='utf8') as f:
            json.dump(plan(git('rev-parse','HEAD'),args.ek),f)
    try:
        for repeat in range(1+args.ek):
            for phase in ([args.tur] if args.tur else [1] if args.mode=='hizli' else [1,2,3]):
                seed=(args.seed if args.seed is not None else SEEDS[phase])+repeat*104729
                check(0<=seed<2**64,'seed out of range')
                folders.append(out/f'tur-{phase}-{seed}')
                execute(folders[-1],args.mode,phase,seed)
        if complete:
            validate_all(out,git('rev-parse','HEAD'),args.ek)
        if full:
            subprocess.run([sys.executable,'-IB',ROOT/'tests/lemmylevni2/denetim_kapi.py',out,'--ek','3'],check=True)
    except (Exception, KeyboardInterrupt) as exc:
        error = type(exc).__name__
        raise
    finally:
        if report:
            summary(out,folders,error)


if __name__=='__main__':
    signal.signal(signal.SIGTERM,signal.default_int_handler)
    sys.exit(main())
