"""Dondurulmuş 192 satırda yalnız süreç içindeki lavapipe ve LLVM ikilisini değiştir."""
import argparse,hashlib,importlib.util,json,os,re,shutil,subprocess
from pathlib import Path
from summary import D,E,ROOT,sha,read,write

WORK=Path('/workspace/scratch/lavastudy')
BASE=Path('/workspace/scratch/v3')
FIRST=Path('/workspace/scratch/match20-lg1rqs5v')
SECOND=Path('/workspace/scratch/recheck20-ztwwb7ls')
NETS=('base','alt')
JOBS=('160956092645','160956092899')
JOB_HASH='f8926944f414d357363da3f4e4c37fe9a906a69f207f819ffd1a922f97e484f9'
PACKAGES={
    'pool/main/l/llvm-toolchain-20/libllvm20_20.1.2-0ubuntu1~24.04.3_amd64.deb':
        'f018e71c72c7a4742fb1aff9dc98b45586f42e6ea464d4918af7e3772b7f0658',
    'pool/main/m/mesa/mesa-vulkan-drivers_25.2.8-0ubuntu0.24.04.5_amd64.deb':
        '899f3708357e1cec871de41f34ab62303ea003f1fff2a41999b792af5e09e065',
    'pool/universe/g/glslang/glslang-tools_15.1.0-2~ubuntu0.24.04.2_amd64.deb':
        '8767bba0e4cc781a5de0da3e662f656664cc3b8de2399aef6755bac61137727e',
}
DEVICES=('LLVM 19.1.7, 256 bits','LLVM 20.1.2, 256 bits')
TOOL=WORK/'root/usr/bin/glslangValidator'
LIB=WORK/'root/usr/lib/x86_64-linux-gnu'
LOCAL=Path('/workspace/scratch/vk/sdk/lib/x86_64-linux-gnu')
PIN='d814accc34a876dfff04061cc6dde60812ae031f04c567c0f4cdb6e8cb8b33a2'


def inputs():
    files=[D/'lavastudy.py',D/'returnaudit.py',D/'returnreplay.py',D/'series.py',
           E/'returnreplay.json',E/'returnaudit.json',E/'fitreturn.json',E/'returnflat.json',
           E/'grove-base.txt',E/'grove-alt.txt',D.parent/'v3.sha256',ROOT/'tests/ci_vulkan218.sh',
           ROOT/'tools/build-mochizuki-renodx.py',ROOT/'.github/workflows/sade-v4-odak.yml']
    assert sha(E/'returnaudit.json')==PIN
    for line in (D.parent/'v3.sha256').read_text().splitlines():
        digest,filename=line.split()
        assert sha(ROOT/filename)==digest
    # The historical record includes its own collector and the original 20-series registry.
    # Verify both versions. The live files have separate pins and the archive keeps its original hashes.
    original=read('lava_sources_21')
    assert set(original)=={'lavastudy.py','series.py'}
    for name,digest in original.items():assert sha(D/'history21'/name)==digest
    previous=read('lava_sources_22')
    assert set(previous)=={'lavastudy.py','series.py'}
    for name,digest in previous.items():assert sha(D/'history22'/name)==digest
    active=read('lava_sources_23')
    assert set(active)=={'lavastudy.py','series.py'}
    for name,digest in active.items():assert sha(D/name)==digest
    return {str(p.relative_to(ROOT)):sha(D/'history20'/p.name if p in (D/'series.py',D/'lavastudy.py')else p)
            for p in files}


def lines(rows):
    out={}
    for row in rows:
        if not row.startswith(('AAGE ','AROW ','RROW ')):continue
        kind,surface,event,method,*fields=row.split()
        if kind=='RROW'and surface not in ('flat','tint'):continue
        if method not in ('V3','larch'):continue
        key='/'.join((kind,surface,event,method))
        assert key not in out and fields
        out[key]=row
    assert len(out)==96
    return dict(sorted(out.items()))


def compare(left,right):
    assert left.keys()==right.keys()
    return [k for k in left if left[k]!=right[k]]


def references(net):
    local=lines(read('fitreturn')['log'][net]+read('returnflat')['log'][net])
    ci=lines((E/('grove-'+net+'.txt')).read_text().splitlines())
    old=read('returnaudit')['comparisons']
    for scope in ('main','flat'):
        keys=[k for k in compare(ci,local)if (k.split('/')[1]in ('flat','tint'))==(scope=='flat')]
        assert sorted(keys)==sorted(old[net+'/'+scope]['changes'])
    return local,ci


def inspect(path,driver):
    log=path.read_text()
    assert not re.search(r'Validation Error|SYNC-HAZARD|VUID-|\bERROR\b',log)
    parts=log.splitlines()
    assert 'llvmpipe ('+driver+') type=4' in parts[0]
    assert parts[-1]=='ADONE 1056 frames 22 scenes 0 locked'
    return dict(device=parts[0],file=sha(path),rows=list(lines(parts).values()))


def expected_spv():
    first,repeat=read('fitreturn'),read('returnreplay')
    assert first['binaries']==repeat['binaries']
    paths={'v3/'+k:v for k,v in first['binaries'].items()}
    for k in ('base.spv','alt.spv','larch/renodx_il_sade.spv','larch/renodx_il_sade_ga.spv'):
        assert first['generated'][k]==repeat['spv'][k]
        paths[k]=repeat['spv'][k]
    assert len(paths)==46
    return paths


def validate_local():
    old=read('returnreplay')
    assert sha(SECOND/'repeat.cpp')==old['generated'] and sha(SECOND/'repeat')==old['binary']
    for k,v in expected_spv().items():
        p=BASE/k[3:]if k.startswith('v3/')else FIRST/k
        assert sha(p)==v
    for f in (FIRST/'larch').glob('*.spv'):
        assert sha(f)==old['spv']['larch/'+f.name]
    assert sha(FIRST/'larch/v.comp')==read('fitreturn')['generated']['larch/v.comp']
    assert sha(Path('/workspace/scratch/slang/sdk.tar.gz'))=='bd7afcb0956dee9304f44ed115e9aaa7140704271b5c3294bcb237e3ae67adc7'
    for url,digest in PACKAGES.items():
        assert sha(WORK/Path(url).name)==digest


def build():
    # CI iş akışındaki aynı derleme betiği. Geçici derleyici yalnız bu alt adım için seçilir.
    spec=importlib.util.spec_from_file_location('engine',ROOT/'tools/build-mochizuki-renodx.py')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.slangc=lambda _:Path(shutil.which('slangc'))
    out=WORK/'noble'
    mod.main(ROOT/'third_party/mochizuki',out/'v3',out/'gen',TOOL)
    cmd=[TOOL,'-V','--target-env','vulkan1.3']
    (out/'larch').mkdir(exist_ok=True)
    for net,flags in [('base',[]),('alt',['-DALTERNATE_EDIT'])]:
        subprocess.run([*cmd,*flags,ROOT/'tests/fast217.comp','-o',out/(net+'.spv')],check=True)
    for suffix,flags in [('',[]),('_ga',['-DNR_STYLE_GRADE_CLOSED'])]:
        subprocess.run([*cmd,'-DLEMMY_SADE',*flags,'-I'+str(ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'),
                        FIRST/'larch/v.comp','-o',out/'larch'/('renodx_il_sade'+suffix+'.spv')],check=True)
    for k in expected_spv():
        subprocess.run(['spirv-val','--target-env','vulkan1.3',out/k],check=True)


def repeat():
    # Eski yürütülebilir dosya, ağlar ve gösterim shader'ları kullanılır.
    icd=str(WORK/'root/usr/share/vulkan/icd.d/lvp_icd.json')
    env=dict(os.environ,VK_DRIVER_FILES=icd,VK_ICD_FILENAMES=icd,LP_NUM_THREADS='1',NR_RDX_DIRECT_READBACK='1',
             LD_LIBRARY_PATH=str(LIB)+':'+os.environ['LD_LIBRARY_PATH'])
    for net in NETS:
        log=WORK/('driver-'+net+'.log')
        with log.open('w')as fh:
            subprocess.run([SECOND/'repeat',FIRST/(net+'.spv'),BASE,FIRST/'larch',FIRST/'nofit',FIRST/'openlamp',FIRST/'paired'],
                           cwd=WORK,env=env,stdout=fh,stderr=subprocess.STDOUT,check=True)
        inspect(log,DEVICES[1])


def local_tools():
    def value(*args):
        return subprocess.check_output(args,text=True,stderr=subprocess.STDOUT).splitlines()[0].strip()
    cpu=Path('/proc/cpuinfo').read_text().split('\n\n')[0]
    model=re.search(r'^model name\s*:\s*(.*)$',cpu,re.M)[1]
    flags=re.search(r'^flags\s*:\s*(.*)$',cpu,re.M)[1].split()
    chosen='sse4_1 avx avx2 f16c fma avx512f avx512_fp16'.split()
    packages={}
    for name in ('mesa-vulkan-drivers','glslang-tools','spirv-tools','vulkan-validationlayers'):
        path,=Path('/workspace/scratch/vk/mirror').rglob(name+'_*.deb')
        packages[name]=value('dpkg-deb','-f',path,'Version')
    for name in ('libllvm19','libvulkan1'):
        packages[name]=value('dpkg-query','-W','-f=${Version}',name)
    return dict(os=Path('/etc/os-release').read_text().splitlines()[0],cpu=model,
                features=[k for k in chosen if k in flags],packages=packages,
                glslang=value('glslangValidator','--version'),ubuntu_glslang=value(TOOL,'--version'),
                slang=value('slangc','-version'),host=value('g++','--version'),
                modules={str(p):sha(p)for p in (LOCAL/'libvulkan_lvp.so',LIB/'libvulkan_lvp.so',
                      Path('/usr/lib/x86_64-linux-gnu/libLLVM.so.19.1'),LIB/'libLLVM.so.20.1',TOOL,
                      Path(shutil.which('glslangValidator')),Path('/usr/lib/x86_64-linux-gnu/libvulkan.so.1'))})


def analyse(doc):
    out={}
    for net in NETS:
        original,ci=references(net)
        a,b=doc['rows'][net]
        for i,data in enumerate((a,b)):
            assert DEVICES[i]in data['device']
        saved,driver=[lines(t['rows'])for t in (a,b)]
        out[net]=dict(n=len(ci),prior_ci=compare(ci,original),
                      first_second=compare(original,saved),driver_ci=compare(ci,driver),
                      driver_local=compare(saved,driver))
    return out


def verify(doc):
    assert doc['inputs']==inputs() and doc['packages']==PACKAGES
    assert doc['frames']==2112 and tuple(doc['rows'])==NETS
    assert doc['spv_rebuild']==expected_spv()
    assert doc['binary']==read('returnreplay')['binary']
    assert doc['comparisons']==analyse(doc)
    assert hashlib.sha256(json.dumps(doc['github'],indent=2).encode()+b'\n').hexdigest()==JOB_HASH
    for net,job,n in zip(NETS,JOBS,(24,33),strict=True):
        excerpts=doc['github'][job]
        assert sha(E/('grove-'+net+'.txt')) in excerpts[-1]
        assert sum(DEVICES[1] in x for x in excerpts)==5
        row=doc['comparisons'][net]
        assert row['n']==96 and len(row['prior_ci'])==n
        assert row['first_second']==row['driver_ci']==[]
        assert row['driver_local']==row['prior_ci']
    return True


def collect():
    validate_local()
    jobs=WORK/'jobs.json'
    github=json.loads(jobs.read_text())if jobs.is_file()else read('lavastudy')['github']
    assert tuple(github)==JOBS
    doc=dict(inputs=inputs(),github=github,packages=PACKAGES,local=local_tools(),frames=2112,
             binary=sha(SECOND/'repeat'),spv_rebuild={k:sha(WORK/'noble'/k)for k in expected_spv()},
             rows={net:[inspect(SECOND/(net+'.txt'),DEVICES[0]),inspect(WORK/('driver-'+net+'.log'),DEVICES[1])]for net in NETS})
    doc['comparisons']=analyse(doc)
    return doc


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimleri etkinleştir')
    parser=argparse.ArgumentParser()
    parser.add_argument('--collect',action='store_true')
    parser.add_argument('--rerun',action='store_true')
    args=parser.parse_args()
    if args.rerun or args.collect:
        os.environ.update(TMPDIR=str(WORK),MESA_SHADER_CACHE_DIR=str(WORK/'cache'))
        if args.rerun:
            validate_local()
            build()
            repeat()
        doc=collect()
        verify(doc)
        write('lavastudy',doc)
    else:
        doc=read('lavastudy')
        verify(doc)
    for net,r in doc['comparisons'].items():print(net,r['n'],len(r['prior_ci']),len(r['first_second']),len(r['driver_ci']))
