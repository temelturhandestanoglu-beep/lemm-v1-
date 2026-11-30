#!/usr/bin/env python3
"""V1: unchanged 1.1.4 recipe and source, with the compiler's normal CL macro override."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, os, shlex, subprocess, sys, time
ROOT=Path('/var/tmp/lemmylevni-115-work/v1')
SOURCE=Path('/home/agent/lemmylevni-115-work/source114')
TOOLS=Path('/workspace/lemmylevni-tools')
OUT=ROOT/'native-oldstamp'
SCRIPT=SOURCE/'tools/build-mochizuki-native-cross.py'
REV='e5013a88ee12281b31d363ab5cf0125ae170d9ec'
OLD_COMMIT='89d2bd934c325ad486161dc25aedabfd2e3c32d0'
OLD_MACRO='0.1.0-lemmylevni-1.1.3-89d2bd934c32'
def digest(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(name,obj):
 (ROOT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def utc():return datetime.now(timezone.utc).isoformat()
assert not OUT.exists(), 'Native output must be new'
assert (SOURCE/'SOURCE_REVISION.txt').read_text().strip()==REV
manifest=json.loads((SOURCE/'SOURCE-SHA256.json').read_text())
expected=next(x['sha256'] for x in manifest['files'] if x['path']=='tools/build-mochizuki-native-cross.py')
assert digest(SCRIPT)==expected
baseline=Path('/workspace/library-files/lemmylevni-1.1.4-20261130/base113/opennr/MochizukiNative.dll')
assert OLD_MACRO.encode() in baseline.read_bytes()
env=dict(os.environ)
assert not env.get('CL') and not env.get('_CL_'), 'Unexpected inherited compiler options'
env['CL']='/clang:-UNR_BUILD_STAMP /clang:-DNR_BUILD_STAMP=\\"'+OLD_MACRO+'\\"'
old_evidence=Path('/workspace/library-files/lemmylevni-1.1.4-20261130/final-native/native/commands.json')
rows=json.loads(old_evidence.read_text())
original=next(row['command'] for row in rows if row.get('name')=='nr_runtime')
diagnostic=[v.replace('/workspace/scratch/a61e04918716/src',str(SOURCE)).replace('/workspace/library-files/lemmylevni-1.1.4-20261130/final-native/native',str(OUT)) for v in original]
diagnostic.insert(1,'-###')
probe=subprocess.run(diagnostic,env=env,capture_output=True,text=True)
(ROOT/'compiler-effective-argv.txt').write_text(probe.stdout+probe.stderr)
cc1=next(shlex.split(line) for line in probe.stderr.splitlines() if '-cc1' in line)
macros=[]
for i,arg in enumerate(cc1):
 if arg in ('-D','-U') and i+1<len(cc1) and 'NR_BUILD_STAMP' in cc1[i+1]:macros.append([arg,cc1[i+1]])
assert probe.returncode==0 and macros[-2:]==[['-U','NR_BUILD_STAMP'],['-D','NR_BUILD_STAMP="'+OLD_MACRO+'"']], (probe.returncode,macros)
command=[sys.executable,'-B',str(SCRIPT),'--repo',str(SOURCE),'--tools-root',str(TOOLS),'--out',str(OUT),'--clean','--jobs','2','--glslang',str(TOOLS/'glslang-16.5.0/bin/glslang')]
record=dict(schema=1,purpose='V1 stamp-only controlled rebuild; not a 1.1.5 release build',requested_old_commit=OLD_COMMIT,source_revision=REV,source_identity_unchanged=True,source_directory=str(SOURCE),recipe_path=str(SCRIPT),recipe_sha256=digest(SCRIPT),recipe_modified=False,toolchain_modified=False,compiler_option_environment={'CL':env['CL']},stamp_macro_value=OLD_MACRO,stamp_value_source=str(baseline),stamp_value_is_exact_113_packaged_literal=True,raw_recipe_command=command,dry_run_command=diagnostic,dry_run_exit_code=probe.returncode,effective_cc1_stamp_arguments=macros,dry_run_output_sha256=digest(ROOT/'compiler-effective-argv.txt'),build_started_utc=utc(),windows_executed=False,physical_gpu_executed=False,game_executed=False)
save('oldstamp-invocation.json',record)
print(json.dumps({'event':'native-oldstamp-start','source_revision':REV,'old_stamp':OLD_MACRO,'output':str(OUT)}),flush=True)
started=time.monotonic()
with (ROOT/'oldstamp-build.log').open('wb') as stream:
 process=subprocess.Popen(command,cwd=SOURCE,env=env,stdout=stream,stderr=subprocess.STDOUT)
 code=process.wait()
record.update(build_exit_code=code,build_finished_utc=utc(),seconds=round(time.monotonic()-started,3),build_log_sha256=digest(ROOT/'oldstamp-build.log'),recipe_sha256_after=digest(SCRIPT),source_marker_after=(SOURCE/'SOURCE_REVISION.txt').read_text().strip())
result=OUT/'build-result.json'
if result.exists():
 result_data=json.loads(result.read_text())
 record.update(build_result_sha256=digest(result),build_result_source_revision=result_data.get('source_revision'),source_unchanged=result_data.get('source_unchanged'),full_clean_build=result_data.get('full_clean_build'),compiled_translation_units=result_data.get('compiled_translation_units'),built_native_sha256=result_data.get('sha256'))
 record['recipe_result_is_not_standalone_release_evidence']='CL override is documented separately and this binary is diagnostic only.'
record['passed']=code==0 and record.get('source_unchanged') is True and record['recipe_sha256_after']==expected and record['source_marker_after']==REV and record.get('build_result_source_revision')==REV
save('oldstamp-invocation.json',record)
print(json.dumps({k:record.get(k) for k in ['passed','build_exit_code','seconds','source_revision','build_result_source_revision','built_native_sha256']}),flush=True)
sys.exit(0 if record['passed'] else 1)
