"""Count the old render-thread compiles and exercise the embedded branch of the real PSO setup."""
import hashlib
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
amd = root/'OptiScaler/dlssnr/amd'
fixtures = {
    'Foveation': ('Shader', '182a53bc797bb3b8f66a31fa7816b71b6616dfe7c49f6bbee6ebe4fb43f0e767', ['FoveationWarpColour', 'FoveationWarpGuides', 'FoveationUnwarpResult']),
    'BoilFilter': ('BoilFilterShader', 'f81b511958faed80ae5bf598f98122a67e18ea4684fd04d6705eb2cb37974d60', ['BoilPrepare', 'BoilFilter']),
    'Ghost503': ('GhostShader503', '92ba61141aceeb40fab2de9633a082efcdca4f6ff9699d5219e71c5c176918bd', ['GhostReduce503']),
    'GuideRepair': ('GuideRepairShader', 'da25db68c3c882e85457a224eefc6fcca75e0b44578990168b2428a27ad81908',
                    ['GuideLUMA','GuideFIT','GuideFILL','GuideAPPLY','GuideWHOLE','GuideLIGHT']),
}
code = r"""
#include <cassert>
#include <cstddef>
#include <cstring>
#include <stdexcept>
#include <iterator>
#include <string>
#include <utility>
using HRESULT = int;
struct ID3D12PipelineState {};
struct ID3DBlob {
    const void* GetBufferPointer() const { return this; }
    size_t GetBufferSize() const { return 1234; }
};
namespace Microsoft::WRL {
template<class T> struct ComPtr {
    T instance, *p=&instance;
    T* Get(){return p;}
    T** operator&(){return &p;}
    T** ReleaseAndGetAddressOf(){return &p;}
    T** GetAddressOf(){return &p;}
    T* operator->(){return p;}
    explicit operator bool() const {return p!=nullptr;}
};
}
using Microsoft::WRL::ComPtr;
#define IID_PPV_ARGS(x) (x)
#define FAILED(x) ((x)<0)
constexpr unsigned D3DCOMPILE_OPTIMIZATION_LEVEL3 = 32768;
struct D3D12_SHADER_BYTECODE { const void* pShaderBytecode; size_t BytecodeLength; };
struct D3D12_COMPUTE_PIPELINE_STATE_DESC { void* pRootSignature; D3D12_SHADER_BYTECODE CS; };
int compiled=0,created=0;
void Check(int result){assert(result==0);}
struct D3D_SHADER_MACRO { const char* Name; const char* Definition; };
int D3DCompile(const char*,size_t,const char*,const D3D_SHADER_MACRO* macros,void*,const char* entry,const char* profile,
               unsigned flags,unsigned,ID3DBlob**,ID3DBlob**) {
#ifdef LEMMY_GUARD_DXBC
    assert(false && "No shader compiler on the render thread");
#endif
    const char* wanted[]={"WarpColour","WarpGuides","UnwarpResult","Prepare","Filter","ReduceGhost503"};
    assert(compiled<12 && !std::strcmp(profile,"cs_5_0"));
    if (compiled<6) {
        assert(!macros && !std::strcmp(entry,wanted[compiled]));
    } else {
        const char* defines[]={"LUMA","FIT","FILL","APPLY","WHOLE","LIGHT"};
        assert(!std::strcmp(entry,"main") && !std::strcmp(macros[0].Name,defines[compiled-6]));
        assert(!std::strcmp(macros[0].Definition,"1") && !macros[1].Name);
    }
    assert(flags==(compiled<3 || compiled>=6 ? 32768u : 0u));
    ++compiled;
    return 0;
}
struct Device {
    int CreateComputePipelineState(D3D12_COMPUTE_PIPELINE_STATE_DESC* desc, ID3D12PipelineState** out) {
        assert(out && desc->pRootSignature && desc->CS.pShaderBytecode);
        ++created;
#ifdef LEMMY_GUARD_DXBC
        assert(compiled==0);
        assert(desc->CS.BytecodeLength==1 && *static_cast<const unsigned char*>(desc->CS.pShaderBytecode)==created);
#else
        assert(desc->CS.BytecodeLength==1234);
#endif
        return 0;
    }
};
"""
names = [name for _, _, entries in fixtures.values() for name in entries]
code += 'namespace LemmyGuardDxbc {\n'
for i, name in enumerate(names, 1):
    code += 'constexpr unsigned char ' + name + '[]={' + str(i) + '};\n'
code += '}\n'
for file, (shader, digest, entries) in fixtures.items():
    src = (amd/(file+'.h')).read_text(encoding='utf-8')
    hlsl = re.search(r'char '+shader+r'\[\] = R"\((.*?)\)";', src, re.S)[1]
    if file == 'BoilFilter':
        # Compile the current host paths below. Pin the tiled shader separately,
        # then use the reviewed inverse to check the original first-use fixture.
        assert hashlib.sha256(hlsl.encode()).hexdigest() == 'f8dbed5cdda016c1ce0712dbf8e7af0daa6707dbbd4ec4fb1c1137849e819806'
        proof = runpy.run_path(str(Path(__file__).with_name('timing_review217.py')))
        key = 'OptiScaler/dlssnr/amd/BoilFilter.h'
        prior = proof['undo'](key, src.encode(), proof['REVIEW_BOIL222'][key]).decode()
        hlsl = prior.split('BoilFilterShader[] = R"(', 1)[1].split(')";', 1)[0]
    if file == 'Ghost503':
        # Reverse ONLY the reviewed grid-index fast path, then verify the unchanged d0cff78 hash.
        for now, before in (
            ("""    // Uniform flag for one-to-one guide grids. Keep the original UV arithmetic for scaled guides.
    uint2 dp=uint2(p), mp=uint2(p);
    [branch] if ((history & 2u)==0)
    {
        float2 uv=(float2(p)+.5)/float2(size);
        dp=min(uint2(uv*depthSize),depthSize-1);
        mp=min(uint2(uv*mvSize),mvSize-1);
    }
    float d=Depth.Load(int3(dp,0));""", """    float2 uv=(float2(p)+.5)/float2(size);
    float d=Depth.Load(int3(min(uint2(uv*depthSize),depthSize-1),0));"""),
            ('Flow.Load(int3(mp,0))', 'Flow.Load(int3(min(uint2(uv*mvSize),mvSize-1),0))'),
            ('if ((history & 1u)==0)', 'if (history==0)'),
        ):
            assert hlsl.count(now) == 1
            hlsl = hlsl.replace(now, before)
    assert hashlib.sha256(hlsl.encode()).hexdigest() == digest
    if file == 'GuideRepair':
        begin = src.index('            return false;', src.index('device->CreateRootSignature('))
        section = src[src.index('\n',begin):src.index('        return ready_ = true;',begin)]
        code += """
using UINT = unsigned;
template<class T> using Com = ComPtr<T>;
bool runGuideRepair(){
    constexpr UINT kPasses=6;
    Device d, *device=&d;
    Com<int> root_;
    Com<ID3DBlob> errors;
    Com<ID3D12PipelineState> pipeline_[kPasses];
    constexpr char GuideRepairShader[]="test";
""" + section + 'return true;}\n'
        continue
    begin = src.index('\n', src.index('Check(device->CreateRootSignature('))
    section = src[begin:src.index('        D3D12_DESCRIPTOR_HEAP_DESC hd', begin)]
    code += 'void run' + file + '(){\n'
    code += 'Device d, *device=&d; ComPtr<int> root; ComPtr<ID3DBlob> b,e,blob,errors;\n'
    code += 'ComPtr<ID3D12PipelineState> warpColour,warpGuides,unwarp,prepare,filter;\n'
    if file=='Ghost503':
        code += 'ComPtr<ID3D12PipelineState> pipeline;\n'
    code += 'constexpr char ' + shader + '[]="test";\n' + section + '}\n'
code += """
int main() {
    runFoveation(); runBoilFilter(); runGhost503(); assert(runGuideRepair());
    assert(created==12);
#ifdef LEMMY_GUARD_DXBC
    assert(compiled==0);
#else
    assert(compiled==12);
#endif
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'test'
    for mode in ([], ['-DLEMMY_GUARD_DXBC']):
        subprocess.run(['g++', '-std=c++20', '-O2', *mode, '-x', 'c++', '-', '-o', exe],
                       input=code, text=True, check=True)
        subprocess.run([exe], cwd=tmp, check=True)
print('PASS first use: four pinned HLSL inputs, 12 PSOs, runtime compiler calls 12 -> 0 in x64 embedded build')
