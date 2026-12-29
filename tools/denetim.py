"""Single project audit command. Runs checks and verifies evidence, never publishes."""
import argparse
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
    (1,'menu_routes222','30720','Pasif çizim, rota seçimi ve ret'),
    (1,'menu_round222','64 cross/session','Tercihleri diske kaydetme ve yeniden başlatma'),
    (1,'status222','PASS actual ImGui','İki dilde etkin durum ve eski örnek'),
    (1,'skin222','PASS 1280','Ten, otomatik güç ve eski ayarlar'),
    (1,'dx9_reset222','4628 checks, 0 failures','Köprü nesli, boyut değişimi ve yeniden bağlama'),
    (1,'foveation210','missing=0/141','İç grid ve model teslimi, iki yön'),
    (2,'nr_overlap222','PASS NR overlap','Bekleyen iş, ikinci değerlendirme, iptal'),
    (2,'memory213','PASS memory213','Kaynak bırakma, hata ve aygıt kaybı'),
    (2,'boil_filter222','PASS BoilFilter','Kuyruk, yükleme, sahiplik ve çit'),
    (2,'boil_pass222','PASS BoilPass','Hata sonrası yeniden kullanım ve iki filtre'),
    (2,'person222','PASS person','İsteğe bağlı yardımcı, eksik dosya, maske'),
    (2,'age502','PASS #502','Gönderim ve iptal sırasında kaynak yaşı'),
    (3,'benchmark222','NR omitted=290 intervals=9000 confirmed=8711 usable=0','Seyrek kanıtla geçersiz ölçüm'),
    (3,'ghost503_runtime','PASS #503','Model, hareket, derinlik ve geçmiş engelleri'),
    (3,'depth503','age=0','İki derinlik yönü, bilinmeyen durum'),
    (3,'reuse217','PASS reuse217','Gecikmiş kaynak ve iş kimliği'),
    (3,'../lab222/fps/test_measure','\nOK','Görüntüleme süreleri, üretim, GPU tamamlanması'),
]
QUICK = {'audit_sequence','nr_overlap222','ghost503_runtime','benchmark222'}
SEEDS = {1:221221, 2:222222, 3:223223}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(['git', *args],cwd=ROOT,text=True).strip()


def selected(mode, phase):
    return [c for c in CASES if (c[1] in QUICK if mode=='hizli' else c[0] in (0,phase))]


def validate(folder, sha, mode, phase, seed):
    data = json.loads((folder/'result.json').read_text(encoding='utf8'))
    check((data['sha'],data['mode'],data['phase'],data['seed'])==(sha,mode,phase,seed),'wrong receipt scope')
    check(data['platform']=='Linux' and data['compiler'] and data['python'],'toolchain')
    wanted = selected(mode,phase)
    check(len(data['results'])==len(wanted)>0,'incomplete inventory')
    for row, (_,name,expected,behavior) in zip(data['results'],wanted):
        check((row['name'],row['expected'],row['behavior'])==(name,expected,behavior),'wrong test')
        check(type(row['rc']) is int and row['rc']==0 and row['required'] is True and row['seconds']>0,name)
        raw=(folder/(Path(name).name+'.log')).read_bytes()
        text=raw.decode('utf8','replace')
        check(digest(raw)==row['sha256'] and expected in text and row['result']=='pass' and
              not re.search(r'(?im)^(?:FAIL(?:ED)?\b|SKIP(?:PED)?\b)|\bskipped=\d+|Ran 0 tests',text),name+' invalid log')
        if name=='audit_sequence':
            counts='valid=512 invalid=3584' if phase==3 else 'valid=64 invalid=448'
            check(f'phase={phase} seed={seed} {counts}' in text, 'wrong seed or zero trials')
    return data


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
        run=subprocess.run(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=600)
        raw=run.stdout
        (folder/(Path(name).name+'.log')).write_bytes(raw)
        ok=run.returncode==0 and expected.encode() in raw
        rows.append(dict(name=name,expected=expected,behavior=behavior,command=cmd,required=True,rc=run.returncode,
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
    cli.add_argument('mode',choices=['hizli','kapsamli','yayin'])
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
    if args.mode=='yayin':
        check(all((args.run,args.lab,args.zip,args.reviews)) and not (args.ek or args.tur or args.seed is not None),
              'yayin requires --run, --lab, --zip and --reviews')
        sys.path.insert(0,str(ROOT/'tools'))
        import yayin_kanit
        return yayin_kanit.verify(out,args.run,args.lab,args.zip.resolve(),args.reviews.resolve())
    for repeat in range(1+args.ek):
        for phase in ([args.tur] if args.tur else [1] if args.mode=='hizli' else [1,2,3]):
            seed=(args.seed if args.seed is not None else SEEDS[phase])+repeat*104729
            check(0<=seed<2**64,'seed out of range')
            execute(out/f'tur-{phase}-{seed}',args.mode,phase,seed)


if __name__=='__main__':
    main()
