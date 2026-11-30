#!/usr/bin/env python3
from pathlib import Path
import ctypes,ctypes.util,hashlib,json,re,subprocess
ROOT=Path('/var/tmp/lemmylevni-115-work/v1')
REPO=Path('/workspace/scratch/a61e04918716/src')
OLDREV='89d2bd934c325ad486161dc25aedabfd2e3c32d0';NEWREV='e5013a88ee12281b31d363ab5cf0125ae170d9ec'
OLD=Path('/workspace/library-files/lemmylevni-1.1.3-final2-validation-20261130/native')
NEW=Path('/workspace/library-files/lemmylevni-1.1.4-20261130/final-native')
SCRIPTS={'native':'tools/build-mochizuki-native-cross.py','nr':'packaging/h025/rebuild/build-mochizuki-cross.py','nr-replay':'tools/build-nr-replay-cross.py'}
def sha(b):return hashlib.sha256(b).hexdigest()
def file_sha(p):return sha(Path(p).read_bytes())
def get_commands(directory):
 p=directory/'commands.json'
 if p.exists():return json.loads(p.read_text())
 return json.loads((directory/'build-result.json').read_text())['commands']
def closure(source_paths,commands,repo):
 include=[];forced=[]
 for row in commands:
  for arg in row['command']:
   if arg.startswith('/I') and len(arg)>2:
    p=Path(arg[2:])
    if p.is_dir() and p not in include:include.append(p)
   elif arg.startswith('/FI') and len(arg)>3:
    p=Path(arg[3:])
    if p.is_file() and p not in forced:forced.append(p)
 pending=[Path(p) for p in source_paths if Path(p).suffix in ('.c','.cc','.cpp')]+forced
 seen=set();unresolved=set();paths=[]
 while pending:
  path=pending.pop().resolve()
  if path in seen:continue
  seen.add(path)
  text=path.read_text(errors='replace')
  paths.append(str(path))
  for m in re.finditer(r'^\s*#\s*include\s*(["<])([^">\r\n]+)[">]',text,re.M):
   name=m[2].replace('\\','/')
   candidates=([path.parent/name] if m[1]=='"' else [])+[d/name for d in include]
   match=next((p.resolve() for p in candidates if p.is_file()),None)
   if match:pending.append(match)
   elif m[1]=='"':unresolved.add(name)
 project=[str(Path(p).relative_to(repo)) for p in paths if Path(p).is_relative_to(repo)]
 return dict(method='Conservative recursive literal #include resolution using recorded /I and /FI paths; preprocessor conditions are not evaluated. SDK angle headers are outside this project-header closure.',project_files=sorted(project),project_file_count=len(project),generated_or_other_paths=sorted(p for p in paths if not Path(p).is_relative_to(repo)),unresolved_quoted_includes=sorted(unresolved),config_h_included='OptiScaler/Config.h' in project,present_experimental_h_included='OptiScaler/dlssnr/amd/PresentExperimental.h' in project)
lib=ctypes.CDLL(ctypes.util.find_library('xxhash'));xx=lib.XXH3_64bits;xx.argtypes=(ctypes.c_void_p,ctypes.c_size_t);xx.restype=ctypes.c_uint64
def path_hash(path):
 value=path.encode();return format(xx(value,len(value))&0xffffffff,'X')
result=dict(schema=1,source_113=OLDREV,source_114=NEWREV,repo=str(REPO),roles={},path_mangling_primary_source=dict(url='https://github.com/llvm/llvm-project/blob/llvmorg-20.1.2/clang/lib/AST/MicrosoftMangle.cpp',git_blob_sha='42b735ccf4a2ce4fbd2e17b4a2c5ebc1c4db1d20',inspected_lines=[488,516],mechanism='MSVC anonymous namespace names use the low 32 bits of XXH3 over the main-source filename as passed on the compiler command line.'))
for role,script in SCRIPTS.items():
 oldreport=json.loads((OLD/role/'build-result.json').read_text());newreport=json.loads((NEW/role/'build-result.json').read_text())
 oldcommands=get_commands(OLD/role);newcommands=get_commands(NEW/role)
 compiles=[r for r in newcommands if ('/c' in r['command'] or '-c' in r['command']) and Path(r['command'][0]).name=='clang']
 sources=[r['command'][-1] for r in compiles]
 old_script=subprocess.check_output(['git','-C',str(REPO),'show',OLDREV+':'+script]);new_script=(REPO/script).read_bytes()
 row=dict(recipe=script,recipe_113_sha256=sha(old_script),recipe_114_sha256=sha(new_script),recipe_unchanged=old_script==new_script,old_build_result=str(OLD/role/'build-result.json'),new_build_result=str(NEW/role/'build-result.json'),old_source_revision=oldreport['source_revision'],new_source_revision=newreport['source_revision'],old_binary_sha256=oldreport['sha256'],new_binary_sha256=newreport['sha256'],old_commands=oldcommands,new_commands=newcommands,compile_invocations=len(compiles),compiled_source_paths=sources)
 if role=='nr-replay':
  inputs=newreport['source_sha256'];oldinputs=oldreport['source_sha256']
  row['transitive_project_inputs']=inputs
  row['changed_project_inputs']=[p for p in inputs if inputs[p]!=oldinputs.get(p)]
  row['config_h_included']='OptiScaler/Config.h' in inputs;row['present_experimental_h_included']='OptiScaler/dlssnr/amd/PresentExperimental.h' in inputs
 else:
  row['include_closure']=closure(sources,newcommands,REPO)
  path_mappings=[]
  for newcommand in compiles:
   if newcommand['command'][-1].endswith(('.cpp','.c')):
    source=newcommand['command'][-1];stem=Path(source).stem
    oldmatch=next((r for r in oldcommands if r.get('name')==newcommand.get('name') and '/c' in r['command']),None)
    if oldmatch:
     oldpath=oldmatch['command'][-1];newpath=source
     oldhash=path_hash(oldpath);newhash=path_hash(newpath)
     oldobj=OLD/role/'obj'/(stem+'.obj');newobj=NEW/role/'obj'/(stem+'.obj')
     oldtoken=('?A0x'+oldhash+'@').encode();newtoken=('?A0x'+newhash+'@').encode()
     if oldobj.exists() and newobj.exists() and oldtoken in oldobj.read_bytes() and newtoken in newobj.read_bytes():
      path_mappings.append(dict(source_stem=stem,old_path=oldpath,new_path=newpath,old_xxh3_low32=oldhash,new_xxh3_low32=newhash,tokens_observed_in_both_object_files=True,old_object=str(oldobj),new_object=str(newobj)))
  row['proven_anonymous_namespace_path_hashes']=path_mappings
 result['roles'][role]=row
scope=['third_party/mochizuki','OptiScaler/dlssnr/backend','tools/nr-replay-136.cpp',*SCRIPTS.values()]
command=['git','-C',str(REPO),'diff','--name-only',OLDREV,NEWREV,'--',*scope]
p=subprocess.run(command,capture_output=True,text=True);assert p.returncode==0
result['unchanged_runtime_scope']=dict(command=command,exit_code=p.returncode,changed_paths=p.stdout.splitlines(),unchanged=p.stdout=='')
(ROOT/'source-recipes.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:dict(compiles=v['compile_invocations'],recipe_unchanged=v['recipe_unchanged'],path_hash_examples=len(v.get('proven_anonymous_namespace_path_hashes',[])),closure_files=v.get('include_closure',{}).get('project_file_count'),config_h_included=v.get('include_closure',v).get('config_h_included'),present_experimental_h_included=v.get('include_closure',v).get('present_experimental_h_included')) for k,v in result['roles'].items()},indent=2))
