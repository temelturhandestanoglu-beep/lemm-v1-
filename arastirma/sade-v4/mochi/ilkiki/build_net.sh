#!/usr/bin/env bash
# Build an isolated, CPU-only V3 control using the checked-in treatment-independent depth host.
# Run after mesa_ci.sh "$lab" deps, in parallel with the Mesa compilation.
set -euo pipefail
umask 077
lab=$(realpath -m "${1:?outside-checkout working directory required}")
mo=$(realpath arastirma/sade-v4/mochi)
case "$lab/" in "$PWD/"*) echo 'Choose a scratch lab outside the repository' >&2; exit 1;; esac
mkdir -p "$lab/assets" "$lab/build"
archive="$lab/assets/Lemmylevni-2.1.19-Tam-Kurulum.zip"
if [[ -n ${SADE_INSTALL_ZIP:-} ]]; then
    archive=$(realpath "$SADE_INSTALL_ZIP")
elif [[ ! -f "$archive" ]]; then
    url=https://api.github.com/repos/temelturhandestanoglu-beep/lemm-v1-/releases/assets/942962998
    token=${GH_TOKEN:-${GITHUB_TOKEN:-}}
    if [[ -n "$token" ]]; then
        printf 'Authorization: Bearer %s\n' "$token" |
            curl -fsSL --proto '=https' --retry 4 -H @- -H 'Accept: application/octet-stream' "$url" -o "$archive.part"
    else
        curl -fsSL --proto '=https' --retry 4 'https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.19/Lemmylevni-2.1.19-Tam-Kurulum.zip' -o "$archive.part"
    fi
    mv "$archive.part" "$archive"
fi
unset token GH_TOKEN GITHUB_TOKEN
# Pin the headers used by tests/ci_vulkan218.sh. Debian's loader is sufficient,
# but the system headers can predate the shader float8 declarations.
vkref=69adb3b9f65bd88e3b1794dc04dd3a9de660f13b
vkh="$lab/vulkan-headers"
git init -q "$vkh"
git -C "$vkh" fetch -q --depth 1 https://github.com/KhronosGroup/Vulkan-Headers.git "$vkref"
git -C "$vkh" checkout -q FETCH_HEAD
[[ $(git -C "$vkh" rev-parse HEAD) == "$vkref" ]]
export LEMMYLEVNI_VULKAN_HEADERS="$vkh/include"
cd "$mo"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B assets.py "$archive" "$lab/assets"
python3 -B assets.py "$archive" "$lab/assets" --verify > "$lab/assets.txt"
# Some glslang builds emit LocalSizeId by default at SPIR-V 1.6. The repository probe
# requires OpExecutionMode LocalSize, so use SPIR-V 1.5 for the probe only, still Vulkan 1.3.
cat > "$lab/net_glslang" <<'GLSL'
#!/usr/bin/env bash
set -eu
case "${!#}" in
*/wave32.comp) exec glslangValidator "$@" --target-env spirv1.5 ;;
*) exec glslangValidator "$@" ;;
esac
GLSL
chmod 700 "$lab/net_glslang"
python3 -B build.py --host-only --glslang "$lab/net_glslang" --out "$lab/build"
python3 -B build.py --host-only --glslang "$lab/net_glslang" --out "$lab/build" --verify
python3 -B cpu_host.py "$lab/build" "$lab/large/build"
python3 -B - "$lab" <<'PY'
from pathlib import Path
import hashlib, json, shutil, subprocess, sys, os
import build as b
from batch import build_batch as bb
from depth42 import build_depth as bd
lab=Path(sys.argv[1])
base=lab/'large/build'
out=lab/'depth42/build'
out.mkdir(parents=True)
stock=lab/'assets/small/dlssnr-amd/shaders/renodx'
target=lab/'build/renodx/v3'
shutil.copytree(stock,target)
for name,pin in zip(b.PAIR,b.PAIRS['v3'][1:]):
    b.check(b.sha(target/name)==pin,'stock V3 pair mismatch')
    subprocess.run(['spirv-val','--target-env','vulkan1.3',target/name],check=True)
for name,pin in bd.SOURCE.items():
    b.check(b.sha(bd.MOCHI/name)==pin,'changed depth source '+name)
b.check(b.sha(b.RUNTIME)==bb.TOOLS and b.sha(b.REPO/'tests/reno_gpu216_vk.cpp')==bb.GPU,'changed host inputs')
files=sorted(f for f in (base/'core').rglob('*') if f.is_file())
table=''.join(b.sha(f)+' '+f.relative_to(base).as_posix()+'\n' for f in files)
b.check(hashlib.sha256(table.encode()).hexdigest()==bb.CORE,'CPU core mismatch')
bd.BASE=base
source=out/'depth.cpp'
source.write_text(bd.generate(bb))
expected=json.loads((bd.HERE/'build.json').read_text())
b.check(b.sha(source)==expected['products']['depth.cpp'] and b.sha(Path(bd.__file__))==expected['builder'],'generated depth host mismatch')
challenge=os.environ.get('SADE_SECOND')=='1'
if challenge:
    from ilkiki import second
    source.write_text(second.source(source.read_text()))
# Rebuild and record local toolchain artifacts. Do not pretend they are a previous lab's binaries.
flags=[x.replace(str(b.CORE),str(base/'core')) for x in b.compile_args(base)[:-len(b.SOURCES)]]
objects=[base/name for name in bb.PINS if name.endswith('.o')]
exe=out/'depth'
subprocess.run([*flags,source,*objects,'-pthread','-ldl','-l:libvulkan.so.1','-o',exe],check=True)
record={'products':{f.name:b.sha(f) for f in (source,exe)},'flags':flags,
        'local_cpu':{name:b.sha(base/name) for name in bb.PINS},'core':bb.CORE,
        'sources':bd.SOURCE,'shaders':b.directory_files(target),'weights':b.MODEL,
        'inputs':{x:b.sha(b.HERE/x) for x in ['depth42/depth.py','wavecheck.py','assets.py']}}
if challenge:
    record['inputs']['ilkiki/second.py']=b.sha(b.HERE/'ilkiki/second.py')
    record['challenge']='cool-2'
(out/'build.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
(lab/'net-root').write_text(str(b.HERE))
print('V3 controls built:',record['products'])
PY
cat > "$lab/run_depth.py" <<'PY'
"""Run fresh V3 controls. Uses repository validators and records local binary identities."""
import argparse, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
lab=Path(__file__).resolve().parent
mo=Path((lab/'net-root').read_text())
sys.path.insert(0,str(mo))
from depth42 import depth as d
from depth42.depth import sha,check
p=argparse.ArgumentParser()
p.add_argument('model',choices=['small','silver'])
p.add_argument('output',type=Path)
p.add_argument('--job',nargs=6,action='append',required=True)
p.add_argument('--compare',type=Path)
args=p.parse_args()
jobs=args.job
d.jobs_checked(jobs)
check(all(j[0]=='v3' for j in jobs),'Only V3 control shaders permitted')
out=args.output.resolve()
out.mkdir(parents=True,exist_ok=False,mode=0o700)
build=lab/'depth42/build'
exe=build/'depth'
base=lab/'assets'/args.model
shaders=lab/'build/renodx/v3'
manifest=json.loads((build/'build.json').read_text())
check(sha(exe)==manifest['products']['depth'] and d.b.directory_files(shaders)==manifest['shaders'],'host or shaders changed')
if manifest.get('challenge')=='cool-2':
    from ilkiki import second
    second.install_validation(d)
for key,pin in manifest['inputs'].items():
    check(sha(mo/key)==pin,'changed validator '+key)
d.assets.check_tree(base,args.model)
for name,pin in zip(d.b.PAIR,d.b.PAIRS['v3'][1:]):
    check(sha(shaders/name)==pin,'V3 mismatch')
large=lab/'large'
driver=large/d.w.DRIVER
env=d.w.environment(large,driver,out)
for key in ('GITHUB_TOKEN','GH_TOKEN'):
    env.pop(key,None)
env.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',
           VK_LAYER_ENABLES='VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT',
           TMPDIR=str(out),XDG_RUNTIME_DIR=str(out))
evidence={'model':args.model,'driver':sha(driver),'build':sha(build/'build.json'),
          'binary':sha(exe),'weights':d.assets.MODELS[args.model][1],
          'pair':{k:sha(shaders/k) for k in d.b.PAIR},'jobs':jobs,
          'env':{k:env[k] for k in (*d.w.MODEL_ENV,'VK_INSTANCE_LAYERS','VK_LAYER_ENABLES')}}
d.w.save(out/'launch.json',evidence)
with tempfile.TemporaryDirectory(dir=lab) as tmp:
    data=Path(tmp)/'inputs'
    shutil.copytree(base,data)
    d.assets.check_tree(data,args.model)
    command=['stdbuf','-oL','-eL',exe,data,args.model]
    for method,power,scene,guide,policy,label in jobs:
        command.extend([shaders,power,scene,guide,policy,out/(label+'.rgba')])
    with (out/'run.log').open('xb') as sink:
        with subprocess.Popen(command,cwd=out,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT) as child:
            for line in child.stdout:
                sink.write(line)
                if line.startswith((b'BLOCK_',b'TRAINED_',b'model=',b'UNSUPPORTED',b'FAIL:',b'measured')) or b'VUID-' in line:
                    print(line.decode(errors='replace').rstrip(),flush=True)
            code=child.wait()
    (out/'status').write_text(str(code)+'\n')
    if code:
        print((out/'run.log').read_text()[-4000:],flush=True)
    rec=d.validate_log((out/'run.log').read_text(),code,args.model,jobs)
    check(sha(driver)==evidence['driver'] and sha(exe)==evidence['binary'] and
          d.b.directory_files(shaders)==manifest['shaders'],'artifacts changed while running')
    cache=data/'dlssnr-amd/pipeline-rdna2.cache'
    if cache.exists():
        check(cache.is_file() and not cache.is_symlink() and cache.stat().st_size==32,'pipeline cache format')
        evidence['cache_header']=sha(cache)
        cache.unlink()
    d.assets.check_tree(data,args.model)
for j in jobs:
    row=rec[j[-1]]
    row.update(d.verify_raw(out,j,row['measurements']))
    print(j[-1],row['rgba_sha256'],flush=True)
result={**evidence,'blocks':rec,'log_sha256':sha(out/'run.log')}
if args.compare:
    prior=json.loads((args.compare/'record.json').read_text())
    for key in ('driver','build','weights','pair','jobs','env','binary'):
        check(result[key]==prior[key],'repeat config drift: '+key)
    # save() sorts JSON object keys. Restore CLI order after checking the label set.
    check(set(prior['blocks'])==set(rec),'repeat labels differ')
    prior['blocks']={k:prior['blocks'][k] for k in rec}
    d.compare(result,prior)
    print('Independent process repeated exactly.')
d.w.save(out/'record.json',result)
PY
echo "Host prepared. After the private ICD and range checks pass, source $lab/env.sh and run python3 -B $lab/run_depth.py MODEL OUT --job v3 POWER SCENE MAP POLICY LABEL ..."
