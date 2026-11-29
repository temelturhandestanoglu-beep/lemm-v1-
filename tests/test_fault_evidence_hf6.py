import argparse
import json
from pathlib import Path
import select
import subprocess
import sys
import tempfile
ROOT = Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--out',required=True)
OUT=Path(parser.parse_args().out).resolve()
OUT.mkdir(parents=True,exist_ok=True)
(OUT/'results.json').write_text(json.dumps({'passed':False,'platform':sys.platform}))
def run(args,**kw):
    result=subprocess.run(args,cwd=ROOT,text=True,capture_output=True,**kw)
    with (OUT/'commands.log').open('a') as log:
        print('$',*args,file=log); print(result.stdout,result.stderr,'exit',result.returncode,file=log)
    return result
def good(args):
    result=run(args)
    if result.returncode: raise RuntimeError(result.stdout+result.stderr)
def decode(path,*args):
    return run([sys.executable,'-B','tools/read-fault-evidence.py',str(path),'--out',str(OUT/'decoded'),*args])
def terminated_writer_preserves_committed_slot(exe,cap):
    child=subprocess.Popen([exe,cap],stdout=subprocess.PIPE,text=True)
    try:
        assert select.select([child.stdout],[],[],10)[0], 'child did not signal readiness'
        assert child.stdout.readline().strip()=='READY'
    finally: child.kill();child.wait(timeout=10)
    assert decode(cap).returncode==0
    report=json.loads((OUT/'decoded/Rapor.json').read_text())
    assert report['header']['pid']==child.pid and report['header']['birth']>0
    assert report['open'][0]['details']=={'expected':77} and report['open'][0]['incomplete_update']
def corrupt_or_wrong_session_is_not_diagnosed(cap):
    path=OUT/'bad.lmvd';path.write_bytes(cap.read_bytes()[:100]); assert decode(path).returncode
    path=OUT/'bridge.log';path.write_text('HF2-IPC session=6 pid=42 generation=8 frame=9 terminateSucceeded=1\n')
    assert decode(cap,'--bridge-log',str(path)).returncode==0
    assert not json.loads((OUT/'decoded/Rapor.json').read_text())['bridge']['verified']
def decoder_controls(cap,tmp):
    """Mutate real wire bytes and re-sign semantic-invalid cases to exercise fail-closed parsing."""
    import importlib.util
    import struct
    spec=importlib.util.spec_from_file_location('lmvd',ROOT/'tools/read-fault-evidence.py')
    cli=importlib.util.module_from_spec(spec);spec.loader.exec_module(cli)
    assert cli.SCHEMA['sites']==cli.site_rows()
    assert cli.SCHEMA['pools']=={'live':[268,64],'history':[29196,256],'failures':[143884,16]}
    assert cli.SCHEMA['record_words']==54 and cli.SCHEMA['header_words']==61 and cli.SCHEMA['size']==152080
    src=cap.read_bytes()
    def mutate(name,change,rejected=True):
        b=bytearray(src);change(b)
        file=tmp/(name+'.lmvd');file.write_bytes(b)
        result=decode(file)
        assert bool(result.returncode)==rejected,name
        return json.loads((OUT/'decoded/Rapor.json').read_text())
    def u32(b,pos): return struct.unpack_from('<I',b,pos)[0]
    def write32(b,pos,val): struct.pack_into('<I',b,pos,val)
    def header(b,i,value):
        write32(b,4+i*4,value)
        write32(b,244,cli.checksum(struct.unpack_from('<60I',b,4)))
    mutate('unknown-version',lambda b:header(b,1,2))
    mutate('foreign-dictionary',lambda b:header(b,2,2))
    mutate('wrong-file-size',lambda b:header(b,3,len(b)-1))
    mutate('bad-product',lambda b:header(b,17,0x41414141))
    mutate('invalid-revision',lambda b:header(b,49,0x23232323))
    mutate('incomplete-header',lambda b:write32(b,0,0))
    mutate('corrupt-metadata',lambda b:write32(b,28,99))
    mutate('trailing-bytes',lambda b:b.extend(b'!'))
    def different_revision(b):
        b[104:200]=b'test (fedcba987654)'.ljust(96,b'\0')
        b[200:244]=(b'a'*40).ljust(44,b'\0')
        header(b,5,64)
    mutate('build-revision-mismatch',different_revision)
    def bank(b,field,val,sign):
        base=268;pub=u32(b,base+4);salt=u32(b,base+8);off=base+16+(pub&1)*216
        write32(b,off+4*field,val)
        if sign:
            write32(b,off+4*53,cli.checksum(struct.unpack_from('<53I',b,off),salt))
    for case,field,val,sign in [('torn',3,999,False),('unknown-site',3,999,True),('wrong-ticket',0,31,True),
                                ('unknown-domain',6,300,True),('unknown-mask',14,0x80000000,True)]:
        report=mutate(case,lambda b:bank(b,field,val,sign),False)
        assert not report['open'] and len(report['coverage']['unreadable'])==1
    log=tmp/'matching.log'
    pid,birth=struct.unpack_from('<I',src,28)[0],struct.unpack_from('<Q',src,32)[0]
    prefix=f'HF2-IPC session=7 generation=8 frame=9 hostPid={pid} hostBirth={birth} '
    def bridge(text):
        log.write_text(text)
        assert decode(cap,'--bridge-log',str(log)).returncode==0
        return json.loads((OUT/'decoded/Rapor.json').read_text())['bridge']
    expr='boundary=fault terminal=0 writeAttempted=1 localHardExpired=1'
    full=bridge(prefix+expr)
    assert full['verified'] and full['observations'][0]['facts']==['local_hard_deadline_observed']
    for before,after in [(f'hostPid={pid}',f'hostPid={pid+1}'),(f'hostBirth={birth}',f'hostBirth={birth+1}'),('generation=8','generation=7'),
                         ('frame=9','frame=8'),('session=7','session=6')]:
        assert not bridge(prefix.replace(before,after)+expr)['verified']
    split=bridge('KANE-DIAG host process created pid=42\nHF2-IPC boundary=fault session=7 generation=8 frame=9 '
                 'terminal=0 writeAttempted=1 localHardExpired=1\nhost termination requested\n')
    assert not split['verified'] and split['partial_lines']==1
    assert not bridge(prefix+'hostPid=43 '+expr)['verified']
    assert not bridge(prefix+'terminateSucceeded=1')['verified']
    assert bridge(prefix+'terminateAttempted=1 terminateSucceeded=1')['observations'][0]['facts']==['termination_request_accepted']
    assert bridge(prefix+'peerObserved=1 peerWait=0 peerExitKnown=1')['observations'][0]['facts']==['peer_exit_observed']
    assert bridge('x'*8193)['truncated']

def integration_contract():
    import xml.etree.ElementTree as ET
    source=(ROOT/'OptiScaler/dllmain.cpp').read_text()
    gpu=source.index('DWORD WINAPI getGpuInfo(')
    assert gpu<source.index('FaultEvidence::InitializeNative()',gpu)<source.index('MochizukiStartRoutes()',gpu)
    assert source.count('FaultEvidence::InitializeNative()')==1
    assert 'FaultEvidence::Stop()' in source[source.index('case DLL_PROCESS_DETACH:'):]
    tree=ET.parse(ROOT/'OptiScaler/OptiScaler.vcxproj')
    compiled=[e.attrib['Include'] for e in tree.iter() if e.tag.endswith('}ClCompile') and 'Include' in e.attrib]
    assert compiled.count(r'diagnostics\FaultEvidence.cpp')==1
    for filename in ('tools/write-build-metadata.ps1','packaging/h025/rebuild/build-optiscaler-cross.py','OptiScaler/BuildInfo.cpp'):
        assert 'resource_build_revision.h' in (ROOT/filename).read_text()
    assert '--out "$EVIDENCE/fault-evidence"' in (ROOT/'.github/workflows/birim-testleri.yml').read_text()

integration_contract()
good([sys.executable,'-B','tests/fault_evidence/review1.py','--out',str(OUT/'review1')])
with tempfile.TemporaryDirectory() as folder:
    tmp=Path(folder)
    for name,src in [('state','tests/fault_evidence_hf6.cpp'),('child','tests/fault_evidence/child.cpp')]:
        good(['c++','-std=c++20','-O2','-g','-pthread','-fsanitize=undefined','-fno-sanitize-recover=all','-I.',src,'-o',str(tmp/name)])
    good([str(tmp/'state')])
    for mode in ('early-stop','stop-init','stop-active','scopes'):
        good([str(tmp/'state'),mode])
    terminated_writer_preserves_committed_slot(tmp/'child',tmp/'killed.lmvd')
    corrupt_or_wrong_session_is_not_diagnosed(tmp/'killed.lmvd')
    decoder_controls(tmp/'killed.lmvd',tmp)
    assert run([tmp/'child',tmp/'killed.lmvd']).returncode==3
    assert decode(tmp/'killed.lmvd').returncode==0
    (OUT/'terminated-child.lmvd').write_bytes((tmp/'killed.lmvd').read_bytes())
suites=[
    'open_span_survives_other_thread_history_wrap','old_token_cannot_end_new_operation','first_error_not_relabelled_by_deferred',
    'capacity_and_ticket_limit','concurrent_complete_records','corrupt_slot_cannot_supply_snapshot_or_retention',
    'early-stop','stop-init','stop-active','scopes',
    'terminated_writer_preserves_committed_slot','corrupt_or_wrong_session_is_not_diagnosed','decoder_controls','integration_contract',
    'create_new_refuses_existing_file','independent_review_regressions'
]
(OUT/'results.json').write_text(json.dumps(dict(passed=True,platform=sys.platform,suites=suites,suite_count=len(suites),
    physical_windows=False,child_termination='POSIX SIGKILL in production inactive-bank publication',sanitizer='UBSan'),indent=2))
print('PASS HF6 recorder, terminated child and decoder')
