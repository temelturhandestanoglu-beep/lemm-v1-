"""Mutate real READY/PASS receipts. Extra manifest lines are parser fixtures only."""
from pathlib import Path
import contextlib
import io
import json
import shutil
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from life223 import PINS, KEYS, EXPECTED, RUNTIME, ROOT, check_run, compare

source=ROOT/'evidence/2.1.23/omur'
sha='6b6224096c77541f1fce82fa81f5d38df75ab03c'
arm='variable-K2'
with tempfile.TemporaryDirectory() as scratch:
    folder=Path(scratch)
    for path in source.glob('variable-*.txt'):
        shutil.copyfile(path,folder/path.name)
    with contextlib.redirect_stdout(io.StringIO()):
        assert compare(folder,folder/'old','variable','initial',sha)==1
    report=folder/(arm+'-job.txt')
    old=report.read_text()
    dll=old.split('MEASURED_MODULE_SHA256 ')[1].splitlines()[0]
    program=json.dumps(dict(source=sha,module=dll.lower(),dxbc=EXPECTED))
    requests='\n'.join('REQUESTED '+item for item in KEYS+['MochizukiOptimizedLayers=0'])
    size,digest=PINS['222'][1:3]
    data=old+f"""VERIFIED_INPUT 2.1.22 18159712774 {size} {digest}
GUARD_DLL {program}
{requests}
RUNTIME_SHA256 {RUNTIME['222']}
TEST_INI_SHA256 {"0"*64}
"""
    def run(text):
        report.write_text(text)
        check_run(folder,'variable','K2','quality',sha)
    run(data)
    bad=[('success','failure'),('uzun-variable-K2','uzun-variable-installed'),('READY','SKIP'),
         ('PASS elapsed','PASS fake'),(dll,PINS['222'][3]),(dll,PINS['220'][3]),(sha,'f'*40),
         ('2.1.22','2.1.20'),(digest,'0'*64),('2.00','3.00'),('OptimizedLayers=0','OptimizedLayers=3'),
         ('NrBackend=mochizuki','NrBackend=other'),('FrameGen Enabled=false','FrameGen Enabled=true'),
         (RUNTIME['222'],'0'*64),('TEST_INI_SHA256','MISSING_INI'),('REQUESTED Enabled=true',''),
         ('REQUESTED Enabled=true','REQUESTED Enabled=true\nREQUESTED Enabled=true'),
         (EXPECTED['Scene'][1],'x'*64),('GUARD_DLL','UNVERIFIED')]
    for fragment,wrong in bad:
        assert fragment in data
        try:
            run(data.replace(fragment,wrong,1))
        except ValueError:
            continue
        raise RuntimeError('accepted mutation '+fragment)
    print('PASS original suspicious verdict retained. Rejected',len(bad),'mutated receipts')
