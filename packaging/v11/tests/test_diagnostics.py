"""Execute read-only PowerShell diagnosis against real PE parser fixtures."""
import importlib.util,json,os,shutil,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('pefixture',Path(__file__).with_name('fixtures.py'))
fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)
PWSH=shutil.which('pwsh') or '/tmp/lmv132-tools/pwsh-7.4.6/pwsh'
class Diagnosis(unittest.TestCase):
 def run_case(self,imports=(),machine=0x14c,name='Game.exe',log=None,nested=False,broken=False):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);exe=root/name;exe.write_bytes(b'MZ' if broken else fixture.pe_bytes(imports,machine))
   if nested:
    d=root/'Binaries/Win64';d.mkdir(parents=True);(d/'Game-Win64-Shipping.exe').write_bytes(fixture.pe_bytes(['d3d12.dll'],0x8664))
   if log is not None:(root/'OptiScaler.log').write_text(log)
   before={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}
   run=subprocess.run([PWSH,'-NoProfile','-NonInteractive','-File',str(ROOT/'packaging/h024/overlay/installer/h024/diagnose.ps1'),'-Target',str(exe),'-Json'],capture_output=True,text=True)
   self.assertEqual(run.returncode,0,run.stdout+run.stderr)
   result=json.loads(run.stdout)
   self.assertEqual(before,{str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()})
   return result
 def test_default_console_translates_pe_states_and_keeps_json_protocol(self):
  script=ROOT/'packaging/h024/overlay/installer/h024/diagnose.ps1'
  with tempfile.TemporaryDirectory() as td:
   for name, payload, expected, state in (
    ('Game.exe',fixture.pe_bytes(['dxgi.dll'],0x8664),'PE bilgisi okundu','pe-read'),
    ('Broken.exe',b'MZ','Geçersiz PE dosyası','invalid-pe'),
   ):
    target=Path(td)/name;target.write_bytes(payload)
    command=[PWSH,'-NoProfile','-NonInteractive','-File',str(script),'-Target',str(target)]
    console=subprocess.run(command,capture_output=True,text=True,check=True).stdout
    self.assertIn(expected,console)
    self.assertNotIn(state,console)
    if state=='pe-read':self.assertIn('DXGI (D3D sürümü bilinmiyor)',console)
    result=json.loads(subprocess.run(command+['-Json'],capture_output=True,text=True,check=True).stdout)
    self.assertEqual(result['executable']['state'],state)
    self.assertEqual(result['version'],'1.4.1')
 def test_malformed_reason_is_unknown(self):
  d=self.run_case(log='NR-CONTINUITY ctx=1 reason=garbage\n');self.assertEqual(d['session']['state'],'log-without-nr-evidence')
 def test_foreign_context_timing_is_not_paired(self):
  d=self.run_case(log='NR-CONTINUITY ctx=1 reason=1\nNR-TIMING-135 ctx=2 waitUs=999\n');self.assertEqual(d['session']['timing'],{})
 def test_bilingual_catalogue_contract(self):
  folder=ROOT/'packaging/h024/overlay/installer/h024'
  tr=json.loads((folder/'diagnostics.tr-TR.json').read_text());en=json.loads((folder/'diagnostics.en-US.json').read_text())
  self.assertEqual(tr.keys(),en.keys())
  import re
  for k in tr:self.assertEqual(re.findall(r'\{[^}]+\}',tr[k]),re.findall(r'\{[^}]+\}',en[k]))
 def test_x86_d3d9_no_logs(self):
  d=self.run_case(['d3d9.dll']);self.assertEqual(d['executable']['bits'],32);self.assertIn('D3D9',d['executable']['apis']);self.assertEqual(d['session']['state'],'no-log')
 def test_launcher_is_not_silently_replaced(self):
  d=self.run_case(name='Launcher.exe',nested=True);self.assertTrue(d['executable']['launcherSuspected']);self.assertEqual(d['executable']['apis'],[]);self.assertEqual(d['candidates'][0]['bits'],64)
 def test_current_cpu_evidence(self):
  d=self.run_case(['dxgi.dll'],log='NR-CONTINUITY calls=9 real=5 off=0 skipped=4 reason=1\nNR-TIMING-135 cpuUs=1200 waitUs=900 inputAgeKnown=true inputAgeMs=2 evidence=CPU-submission-only\n')
  self.assertEqual(d['session']['state'],'nr-submission-seen');self.assertFalse(d['session']['gpuVerified']);self.assertEqual(d['session']['timing']['waitUs'],'900')
 def test_last_observation_off_overrides_old_success(self):
  d=self.run_case(log='NR-CONTINUITY real=99 reason=1\nNR-CONTINUITY real=99 off=1 reason=0\n');self.assertEqual(d['session']['state'],'nr-off')
 def test_truncated_pe_is_diagnostic_not_execution(self):
  d=self.run_case(broken=True);self.assertEqual(d['executable']['state'],'invalid-pe');self.assertEqual(d['executable']['apis'],[])
 def test_dll_strings_are_not_import_evidence(self):
  d=self.run_case(log='loaded filename=d3d12.dll\n');self.assertEqual(d['executable']['apis'],[]);self.assertEqual(d['session']['state'],'log-without-nr-evidence')
 def test_large_tail_keeps_latest_result(self):
  d=self.run_case(log='x'*600000+'\nNR-CONTINUITY real=0 skipped=9 reason=5\n');self.assertEqual(d['session']['state'],'nr-no-output');self.assertTrue(d['session']['logs'][0]['truncated'])
if __name__=='__main__':unittest.main()
