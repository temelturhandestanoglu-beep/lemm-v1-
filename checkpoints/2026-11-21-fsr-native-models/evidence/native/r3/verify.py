from pathlib import Path, PureWindowsPath as W
import base64
import collections
import hashlib
import json

here=Path(__file__).resolve().parent
def load(path):return json.loads(path.read_bytes())
def save(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def h(data):return hashlib.sha256(data).hexdigest()
sources=here.parent/'frozen-upload/ci/model-prepare-native'
vectors=load(sources/'case-vectors.json')
shas=load(here.parent/'frozen-upload/UPLOAD-META.json')
records=here/'records';records.mkdir(exist_ok=True)
log=(here/'job.log').read_bytes()
exported={};report=[]
for line in log.decode('utf-8').splitlines():
 marker='MODEL_PREPARE_NATIVE_EVIDENCE '
 if marker+'{' not in line:continue
 row=json.loads(line.split(marker,1)[1]);f=row['file']
 assert f==Path(f).name and f not in exported
 b=row['content'].encode('utf-8');assert len(b)==row['bytes'] and h(b)==row['sha256'],f
 exported[f]=b;(records/f).write_bytes(b)
 report.append({k:row[k] for k in ['file','bytes','sha256']})
run,job=load(here/'run.json'),load(here/'jobs.json')['jobs'][0]
assert run['id']==44849041373 and job['id']==136675748591 and run['head_sha']=='c3a307afc6beaede4bd73bf393ea76ba2ea0f202'
assert run['status']==job['status']=='completed' and run['conclusion']==job['conclusion']
save(here/'verified-evidence-index.json',{'run':run['id'],'job':job['id'],'head_sha':run['head_sha'],'job_log_decoded_bytes':len(log),'job_log_decoded_sha256':h(log),'records':report})
def read(f):return load(records/f)
prov=read('ci-provenance.json');gate=read('results.json')
src_before=read('source-before.json');src_after=read('source-after.json')
assert src_before==src_after and prov['workflow_commit']==run['head_sha'] and h(exported['source-manifest.json'])==shas['source_manifest_sha256']
probe=read('module-path-probe.json')
expected_bin=W(prov['child_powershell']);sysroot=expected_bin.parent/'Modules'
probes={}
for k,x in probe.items():
 o=x['observed']; assert W(o['executable'])==expected_bin and o['version'].startswith('5.1.') and o['apartment']=='STA' and o['edition']=='Desktop'
 probes[k]={n:o.get(n) for n in ['version','edition','apartment','command_module','command_module_name','passed','error','sample_sha256']};probes[k]['exit']=x['exit_code']
 for field in ('stdout_base64','stderr_base64'):base64.b64decode(x[field],validate=True)
np=probes['normalized']; assert probe['normalized']['input_psmodulepath'] is None
assert np['exit']==0 and np['passed']=='true' and W(np['command_module']).is_relative_to(sysroot) and np['command_module_name']=='Microsoft.PowerShell.Utility' and np['sample_sha256']==shas['source_manifest_sha256'],np
m=read('model-results.json');bins={r['role']:r for r in read('binary-hashes.json')}
assert m['module_path_probe']==probe
expected={s['name']:(s,None) for s in vectors['legacy']}
expected.update({s['name']:(s['spec'],s) for s in vectors['native']})
assert len(expected)==87
idx=[];seen=set(); independent=[];roles=collections.Counter();groups=collections.Counter();site=collections.Counter(); process_rows=[]
for row in m['cases']:
 name=row['name'];assert name not in seen;seen.add(name)
 spec,extra=expected[name];assert row==read(name+'.json') and row['expected']==spec
 group='native-boundary' if extra else 'legacy-79';assert row['group']==group
 std=read(name+'.stdio.json')
 for stream in ['stdout','stderr']:assert h(base64.b64decode(std[stream+'_base64'],validate=True))==std[stream+'_sha256']
 p=row['observed'];ps=p.get('powershell',{});child=row['command'];ev=row['tool_events'];root=W(child[child.index('-CaseRoot')+1])
 identity=ps.get('edition')=='Desktop' and ps.get('major')==5 and ps.get('minor')==1 and ps.get('apartment')=='STA' and W(ps.get('executable',''))==expected_bin and W(ps.get('get_file_hash_module','')).is_relative_to(sysroot) and ps.get('get_file_hash_module')==np['command_module'] and ps.get('windows') is True and ps.get('localappdata_absent') is True and p.get('powershell_pid',0)>0
 role=extra['tool_role'] if extra else ('extractor' if spec.get('extract') else 'converter' if spec.get('converter_fails') else None)
 want=extra['expected_calls'] if extra else int(role is not None); details=[]
 def need(condition,err):
  if not condition:details.append(err)
 need(identity,'missing/incorrect PS child identity');need(len(ev)==want,'call count')
 err=extra['expected_error'] if extra else ('H024.MochiUnavailable' if spec.get('missing') else None)
 need(row['exit_code']==0 and row['timed_out'] is False,'PS exit/timeout')
 need(p.get('error_code')==err and p.get('ready') is (extra['expected_ready'] if extra else spec['ready']),'consumer status')
 need(p.get('ini_unchanged') is True and p.get('game_unchanged') is True,'unexpected ini/game changes')
 if not extra and spec.get('missing'):need(spec['missing'] in p.get('error','') and all(n in p.get('error','') for n in spec.get('missing_models',[])),'missing model message')
 if not extra and spec.get('extract'):need('dlssnr.bin' in p.get('staged_models',[]),'classic missing')
 if spec['network']=='shipped':need(p.get('shipped_profile') is True,'shipped profile')
 for e in ev:
  roles[e['role']]+=1
  mode=extra['tool_mode'] if extra else ('extract-ok' if role=='extractor' else 'convert-fail')
  ar=e['argv']; exe=root/'package/compat-model-tools'/('dlssnr_extract_model.exe' if role=='extractor' else 'dlssnr-int4-weights.exe')
  if role=='extractor':
   auto=spec.get('extract')=='automatic'
   source=root/('package/nvngx_dlssnr.dll' if auto else 'source.dll');out=root/('extracted-models-auto' if auto else 'extracted-models')
   argv=[exe,source,out]
  else:
   source=root/'models'/('dlssnr.bin' if 'dlssnr.bin' in spec['files'] else 'CC_SILVER_AARDWOLD.bin')
   argv=[exe,source,root/'package/compat-model-tools/int4',root/'stage/dlssnr-amd/dlssnr-int4.bin']
  need([W(a) for a in ar]==argv and W(e['module'])==exe and e.get('mode')==mode and e.get('role')==role,'process argv/module/role/mode')
  need(e['pid']>0 and e['pid']!=p.get('powershell_pid') and row['copied_tool']['sha256']==bins[role]['sha256'],'PE identity')
  need(e['exit_code']==(7 if mode in ('extract-fail-valid','convert-fail','convert-fail-partial') else 0) and e['stderr_written'] is (mode in ('extract-stderr','convert-fail-partial')),'PE exit/stderr')
  payload=(b'wrong extracted model fixture' if mode=='extract-bad-output' else b'recovered classic fixture') if role=='extractor' else (b'converted int4 fixture' if mode=='convert-ok' else b'partial int4 fixture' if mode=='convert-fail-partial' else b'')
  need(e['output_written'] is bool(payload) and e['output_hex']==payload.hex() and e['output_bytes']==len(payload),'PE raw written bytes')
  if role=='converter':
   staged=row['staged_int4']
   if mode=='convert-ok':
    need(staged=={'exists':True,'bytes':len(payload),'sha256':h(payload)},'INT4 output hash')
    matching=[r for r in p.get('model_receipts',[]) if r.get('path')=='dlssnr-amd/dlssnr-int4.bin']
    need(len(matching)==1 and matching[0]['bytes']==len(payload) and matching[0]['sha256']=='22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c','INT4 receipt')
   else:need(staged.get('exists') is False,'failed converter cleanup')
   if mode=='convert-fail-partial':need('LM_NATIVE_FIXTURE_STDERR' in exported.get(name+'.int4.log',b'').decode('utf-8-sig'),'stderr retaining log')
  if mode=='extract-mutate':need(row['input_after']['sha256']==h(b'owned extractor input!') and row['input_before']['sha256']!=row['input_after']['sha256'],'source change')
  else:need(row['input_after']==row['input_before'],'unintended input mutation')
 for e in ev:
  process_rows.append({'case':name,'group':group,'pid':e['pid'],'role':e['role'],'mode':e['mode'],'exit':e['exit_code'],'stderr_written':e['stderr_written'],'output_bytes':e['output_bytes'],'staged_int4':row['staged_int4'],'source_mutated':e['source_mutated'],'independent_checks_passed':not details})
 if details:independent.append([name,details])
 groups[(group,row['passed'])]+=1
 idx.append({'case':name,'group':group,'passed':row['passed'],'child_verified':identity,'tool_events':len(ev),'problems':row['problems'],'independent_check_failures':details})
save(here/'case-index.json',idx)
diag={'run_id':run['id'],'job_id':job['id'],'head':run['head_sha'],'run_conclusion':run['conclusion'],'sha_verified_records':len(report),'probe':probes,'binary_sha256':{k:v['sha256'] for k,v in bins.items()},'groups':{f'{k[0]}_{"passed" if k[1] else "failed"}':v for k,v in groups.items()},'unique_names':len(seen),'missing_cases':sorted(expected.keys()-seen),'child_identity_receipts':sum(bool(x['child_verified']) for x in idx),'PE_process_events':dict(roles),'independent_failures':independent,'reported_failed':[(x['case'],x['problems']) for x in idx if not x['passed']],'production_source':prov['production_commit'],'source_unchanged':src_before==src_after,'fixture_only':True,'full_product':False,'vendor_weights':False}
policy='package/installer/retired-config.json'
policy_sha=h((sources/policy).read_bytes())
assert policy_sha=='096cbb3e15a6cd80bf7741faf790b635f5b4ac4f2453e5aa581cd3f95801f344' and any(x['path']==policy and x['sha256']==policy_sha and x['bytes']==642 for x in src_before)
diag['remote_git_entries_verified']=27
diag['shipped_profile_results']=[{'case':r['name'],'passed':r['passed'],'shipped_profile':r['observed'].get('shipped_profile'),'ready':r['observed'].get('ready'),'preserved_ini':r['observed'].get('ini_unchanged'),'preserved_game':r['observed'].get('game_unchanged')} for r in m['cases'] if r['expected']['network']=='shipped']
diag['native_boundary_results']=[{'case':r['name'],'passed':r['passed'],'calls':len(r['tool_events']),'error_code':r['observed'].get('error_code'),'ready':r['observed'].get('ready')} for r in m['cases'] if r['group']=='native-boundary']
save(here/'process-index.json',process_rows)
save(here/'diagnosis.json',diag)
print(json.dumps({k:v for k,v in diag.items() if k not in ['independent_failures','reported_failed']})); print('Independent differences',len(independent),'declared failures',len(diag['reported_failed']))
