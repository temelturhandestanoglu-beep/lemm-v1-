"""Prove the lifecycle tests catch retirement bugs in the actual production cores.
Mutants live in a temporary tree; never modifies product code.
"""
from pathlib import Path
import subprocess,tempfile
root=Path(__file__).resolve().parents[1]
cases=[
 ('consumer fence ignored','NrSourceDetailLifetime.h','return reset && (!target || (completed != UINT64_MAX && completed >= target));','return reset;'),
 ('device removal accepted','NrSourceDetailLifetime.h','completed != UINT64_MAX && completed >= target','completed >= target'),
 ('consumer reset ignored','FoveationLifetime.h','(resetMask & requiredMask) != requiredMask','(resetMask & 1) == 0'),
 ('failed signal unquarantined','NrSourceDetailLifetime.h','void Poison() { poisoned = true; }','void Poison() {}'),
]
with tempfile.TemporaryDirectory() as td:
 tmp=Path(td);inc=tmp/'OptiScaler/dlssnr/amd';inc.mkdir(parents=True);test=tmp/'tests';test.mkdir()
 (test/'nr_resource_lifetime.cpp').write_bytes((root/'tests/nr_resource_lifetime.cpp').read_bytes())
 for label,file,old,new in cases:
  for name in ['NrSourceDetailLifetime.h','FoveationLifetime.h']:
   text=(root/'OptiScaler/dlssnr/amd'/name).read_text()
   if name==file:
    assert old in text;text=text.replace(old,new)
   (inc/name).write_text(text)
  binary=tmp/'probe'
  subprocess.run(['g++','-std=c++20','-O2',str(test/'nr_resource_lifetime.cpp'),'-o',str(binary)],check=True)
  result=subprocess.run([str(binary)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  assert result.returncode!=0,'Surviving unsafe mutant: '+label
  print('CAUGHT:',label)
