#!/usr/bin/env python3
"""Build/check owned Method4 shaders; original upstream assets stay immutable."""
import argparse,hashlib,json,pathlib,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/fast-single-shaders'
COMPILER_ARCHIVE=dict(url='https://github.com/KhronosGroup/glslang/releases/download/16.5.0/glslang-16.5.0-linux-x86_64-release.tar.gz',sha256='b9b1f96acb898a62251b171f7695efcecfc206a530299054071919b06820f657')
PIN='6f7b6b2a89822998094393c3561f3f60add01311885cd72b53b500a625de9f24'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--glslang',type=pathlib.Path);p.add_argument('--check',action='store_true');p.add_argument('--verify',action='store_true');p.add_argument('--install-package',type=pathlib.Path);a=p.parse_args()
 manifest=BASE/'manifest.json'
 if a.verify or a.install_package:
  m=json.loads(manifest.read_text());assert sha(BASE/'st_detail.comp')==m['source_sha256']
  assert m['compiler_sha256']==PIN and m['compiler_archive']==COMPILER_ARCHIVE
  assert [(r['file'],r['install']) for r in m['outputs']]==[(n,'dlssnr-amd/shaders/runtime/'+n) for n in ['st_detail.spv','st_detail16.spv']]
  for row in m['outputs']:assert sha(BASE/row['file'])==row['sha256']
  assert sha(BASE/'LICENSE')==m['license_sha256']
  if a.install_package:
   root=a.install_package.resolve();mapping=root/'installer/runtime-files.txt'
   assert mapping.is_file(),'package must already have installer/runtime-files.txt'
   files=[(row['file'],row['install']) for row in m['outputs']]+[(name,'dlssnr-amd/shaders/runtime/fast-single-source/'+name) for name in ['st_detail.comp','manifest.json','LICENSE']]
   rows=mapping.read_text(encoding='utf-8-sig').splitlines();targets={target for _,target in files}
   rows=[line for line in rows if line.split('\t')[0] not in targets]
   for name,target in files:
    source='compat-assets/'+target;dest=root/source;dest.parent.mkdir(parents=True,exist_ok=True);data=(BASE/name).read_bytes()
    temp=dest.with_suffix(dest.suffix+'.tmp');temp.write_bytes(data);temp.replace(dest)
    assert dest.read_bytes()==data
    rows.append(target+'\t'+sha(dest).upper()+'\t'+source)
   temp=mapping.with_suffix('.tmp');temp.write_text('\n'.join(rows)+'\n');temp.replace(mapping)
  print('source/compiled/installed bytes verified');return
 assert a.glslang and a.glslang.is_file(),'explicit pinned --glslang required'
 if PIN:assert sha(a.glslang)==PIN,'compiler hash mismatch'
 version=subprocess.check_output([str(a.glslang),'--version'],text=True)
 assert '16.5.0' in version
 with tempfile.TemporaryDirectory() as d:
  outputs=[]
  for suffix in ('','16'):
   name='st_detail'+suffix+'.spv';target=pathlib.Path(d)/name
   flags=['-V','--spirv-val','--target-env','vulkan1.3','-S','comp',*(['-DANSWER16=1'] if suffix else [])]
   subprocess.run([str(a.glslang),*flags,'-o',str(target),str(BASE/'st_detail.comp')],check=True)
   outputs.append(dict(file=name,sha256=sha(target),bytes=target.stat().st_size,flags=flags,install='dlssnr-amd/shaders/runtime/'+name))
   if a.check:assert (BASE/name).read_bytes()==target.read_bytes(),'stale compiled shader'
   else:(BASE/name).write_bytes(target.read_bytes())
  m=dict(schema=1,source='st_detail.comp',source_sha256=sha(BASE/'st_detail.comp'),compiler_sha256=sha(a.glslang),compiler_archive=COMPILER_ARCHIVE,license_sha256=sha(BASE/'LICENSE'),compiler_version=version,outputs=outputs,license='MIT',provenance='Owned Method4 apply only. Existing prep/apply/box binaries are not modified or reconstructed.')
  encoded=json.dumps(m,indent=2)+'\n'
  if a.check:assert manifest.read_text()==encoded,'stale manifest'
  else:manifest.write_text(encoded)
 print('Method4 shader build verified')
if __name__=='__main__':main()
