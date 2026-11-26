"""Compile the real host caller gate, inspect production recording/build and deployment."""
import hashlib,json,pathlib,re,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
out=pathlib.Path(sys.argv[1]).resolve();out.mkdir(parents=True,exist_ok=True)
host=(ROOT/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp').read_text()
a=host.index('    if (!Lmxxf()',host.index('// Reject before controls, exposure'));b=host.index('    float capturedExposure',a)
gate=host[a:b]
assert host.index('    RefreshRuntimeStatus();',host.index('const auto declineFrame'))<a<host.index('        SendControls();',a)
code='''#include "OptiScaler/dlssnr/backend/MochizukiFastHost.h"
#include <cassert>
using namespace DlssNr;
namespace LemmylevniControls {struct Options {nr::fast::Settings fast;};Options current;int reads=0;Options Read(){++reads;return current;}}
struct Api {uint32_t features=0;}; Api value,*api=&value;
bool lmxxf=false;bool Lmxxf(){return lmxxf;}int nrCalls=0,bypasses=0;
int* declineFrame(const char*){++bypasses;return nullptr;}
int* caller(){\n'''+gate+'''
++nrCalls;return &nrCalls;}
int main(){for(unsigned features:{0u,1u,2u,4u,7u,8u,15u})for(unsigned method:{0u,3u,4u})for(bool on:{false,true})for(float strength:{0.f,.25f}){api->features=features;auto& s=LemmylevniControls::current.fast;s.on=on;s.method=method;s.detail_strength=strength;nrCalls=bypasses=LemmylevniControls::reads=0;caller();assert(LemmylevniControls::reads==((features&8)?0:1));bool rejected=on&&method==4&&!(features&8);assert(nrCalls==!rejected&&bypasses==rejected);} lmxxf=true;api->features=0;LemmylevniControls::reads=0;caller();assert(LemmylevniControls::reads==0); }
'''
(out/'caller.cpp').write_text(code)
for name,cmd in [('caller-build',['g++','-std=c++20','-I'+str(ROOT),str(out/'caller.cpp'),'-o',str(out/'caller')]),('caller',[str(out/'caller')])]:
 r=subprocess.run(cmd,capture_output=True,text=True);(out/(name+'.log')).write_text(r.stdout+r.stderr);assert r.returncode==0,(name,r.stderr)
runtime=(ROOT/'third_party/mochizuki/windows/src/core/nr_runtime.cpp').read_text()
a=runtime.index('} else if (fs.method == fp::kNeuralDetail)');b=runtime.index('} else {',a);record=runtime[a:b]
assert record.count('dispatch(')==2 and 'f.prep_' in record and 'f.detail_' in record
recordbody=record[record.index('{')+1:]
dispatchcode='''#include "third_party/mochizuki/windows/src/core/nr_fast.hpp"
#include <vector>
#include <cassert>
namespace fp=nr::fast;
std::vector<int> calls;int barriers=0;
void compute_barrier(int){++barriers;}
void dispatch(int,int kernel,unsigned,unsigned,unsigned,const void*,unsigned){calls.push_back(kernel);}
void actual(bool ds){int cmd=0;unsigned nw=33,nh=19,gx=3,gy=2;fp::Settings fs;fs.method=4;struct{int prep_p8=1,prep_tin=2,detail_p8=3,detail_tin=4;}f;
'''+recordbody+'''}
int main(){actual(false);assert((calls==std::vector<int>{2,4})&&barriers==2);calls.clear();barriers=0;actual(true);assert((calls==std::vector<int>{1,3})&&barriers==2);}
'''
(out/'dispatch.cpp').write_text(dispatchcode)
for cmd in [['g++','-std=c++20','-I'+str(ROOT),str(out/'dispatch.cpp'),'-o',str(out/'dispatch')],[str(out/'dispatch')]]:
 r=subprocess.run(cmd,capture_output=True,text=True);assert r.returncode==0,r.stderr
assert not any(x in record for x in ('vkCmdCopy','vkQueue','box1','box2','ctx.image','record_all'))
a=runtime.index('// Optional owned kernels');b=runtime.index('nr::logf("[nr] Passes (fast): ready',a)
assert runtime.index('f.built = true;',a-100)<a and 'catch (' in runtime[a:b] and 'f.built = false' not in runtime[a:b]
source=(ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/fast-single-shaders/st_detail.comp').read_text()
assert re.findall(r'imageLoad\(N,([^)]*)\)',source)==['p']
assert all(x=='p' for x in re.findall(r'imageStore\(N,([^,]*)',source))
assert 'count<2' not in source and 'smoothstep(.125,.375' in source
# Actual packaged bytes and map entries, with unrelated payload retained.
package=out/'package';(package/'installer').mkdir(parents=True,exist_ok=True);mapping=package/'installer/runtime-files.txt';mapping.write_text('legacy\tUNCHANGED\tlegacy\n')
cmd=[sys.executable,str(ROOT/'tools/build-nr-fast-single.py'),'--install-package',str(package)]
r=subprocess.run(cmd,capture_output=True,text=True);assert r.returncode==0,r.stderr
assert mapping.read_text().startswith('legacy\tUNCHANGED\tlegacy\n')
rows=mapping.read_text().splitlines()[1:];assert len(rows)==5
for row in rows:
 target,digest,src=row.split('\t');assert hashlib.sha256((package/src).read_bytes()).hexdigest()==digest.lower()
# Execute actual host Read/Write against existing Win32 fixture; fail-publish must
# preserve the whole Method4 preference tuple, not half-neutralise legacy Fast.
backend=ROOT/'OptiScaler/dlssnr/backend'
controls=(backend/'LemmylevniControls.cpp').read_text().replace('#include <Util.h>','#include <filesystem>\nnamespace Util { inline std::filesystem::path DllPath(){return "/fixture/plugin.dll";} }')
(out/'controls.cpp').write_text(controls+'\nnamespace DlssNr::Backend { void ModelChanged(Kind) {} }\n')
for cmd in [['g++','-std=c++20','-O2','-I'+str(backend),'-I'+str(ROOT/'tests/settings-win-stubs'),str(ROOT/'tests/lemmylevni_profile_roundtrip.cpp'),str(out/'controls.cpp'),'-o',str(out/'roundtrip')],[str(out/'roundtrip')]]:
 r=subprocess.run(cmd,capture_output=True,text=True);assert r.returncode==0,r.stdout+r.stderr
print('PASS real host gate 84 combinations; optional build isolation; prep+apply; immutable neighbor reads;5 deployed assets')
