from pathlib import Path
import subprocess
# Use the same numerical oracle on Windows with the SDK's real DirectXMath implementation.
source=Path('ci/verification158/candidate.cpp').read_text()
text=Path('ci/verification158/test_projection.py').read_text()
import ast
def literal(name):
    return next(ast.literal_eval(n.value) for n in ast.parse(text).body if isinstance(n,ast.Assign)
                and any(isinstance(t,ast.Name) and t.id==name for t in n.targets))
fixture=literal('fixture')
fixture=fixture[:fixture.index('using XMMATRIX=')]+'''#include <DirectXMath.h>
using namespace DirectX;
namespace sl {using float4x4=XMFLOAT4X4;}
struct {XMFLOAT4X4 cameraViewToClip,clipToCameraView;} constData;
bool rev,inf;
bool IsInvertedDepth(){return rev;}
bool IsInfiniteDepth(){return inf;}
'''+fixture[fixture.index('#define LOG_WARN'):]
driver=literal('driver').replace('auto m=constData.cameraViewToClip, inv=constData.clipToCameraView;', 'float m[16],inv[16];std::memcpy(m,&constData.cameraViewToClip,sizeof(m));std::memcpy(inv,&constData.clipToCameraView,sizeof(inv));')
for name,s in [('release',Path('OptiScaler/framegen/dlssg/DLSSG_Common.cpp').read_text()),('candidate',source)]:
    func=s.index('bool DLSSG_Common::SetConstants')
    body=s[s.index('float cameraNear =',func):s.index('    if (_cameraPosition',func)]
    body+=s[s.index('    {\n        XMMATRIX cameraViewToClip',func):s.index('    constData.cameraAspectRatio',func)]
    file=Path(name+'.cpp');file.write_text(fixture+body+driver)
    subprocess.run(['cl','/nologo','/std:c++20','/O2','/fp:fast','/EHsc',str(file)],check=True)
    rc=subprocess.run([str(file.resolve().with_suffix('.exe'))]).returncode
    if (name=='candidate' and rc!=0) or (name=='release' and rc!=1):raise SystemExit(1)
