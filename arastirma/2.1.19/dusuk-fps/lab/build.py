"""Extract exact product methods at build time. Do not patch the engine, SDK or H1."""
from pathlib import Path
import subprocess
import os
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OPTI = ROOT/'OptiScaler'
AMD = OPTI/'dlssnr/amd'
SDK = ROOT/'external/FidelityFX-SDK-v2'


def cut(s, start, end):
    begin = s.index(start)
    return s[begin:s.index(end, begin)]


def textures(p):
    # Texture() to FlowView(), without the guides' own clears and the references of the image guard (2.1.14, 2.1.16):
    # neither takes part in Optical Flow.
    out = cut(p, '    ComPtr<ID3D12Resource> Texture(', '    // openfg-dump')
    for start, end in (('    // Bind these views once per resource set.', '    // 2.1.14: Optical Flow reads an 8-bit frame itself.'),
                       ('    void ReferenceBarriers(', '    bool FlowReady()')):
        if start in out:
            out = out.replace(cut(out, start, end), '')
    return out


def generate(tmp):
    p = (AMD/'PresentExperimental.h').read_text(encoding='utf-8-sig')
    w = (ROOT/'tests/motion/warp.cpp').read_text(encoding='utf-8-sig')
    # The copy shader, pipeline layout, resource states, 6-frame warm-up,
    # scene hold, pyramid and densification are those used by RecordFlow(false).
    parts = [w[:w.index('int main(')],
             cut(p, '#define ffxGetCommandListDX12', 'namespace AmdPresentExperimental')
             .replace('../../../external/', 'external/'),
             '#include "OptiScaler/dlssnr/amd/PresentShaders212.h"',
             'namespace DlssNr::Perf212 { enum class Stage { Allocate }; struct Scope { explicit Scope(Stage) {} }; }',
             'namespace Extracted {',
             cut(p, 'inline void Check(HRESULT', '// The backbuffers'),
             cut(p, 'inline void Transition(', 'struct Context'),
             """struct Flow {
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12GraphicsCommandList> cmd;
    ComPtr<ID3D12Resource> input, depth, motion;
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pipeline;
    DXGI_FORMAT format = DXGI_FORMAT_R8G8B8A8_UNORM;
    UINT width, height;
""",
             cut(p, '    FfxOpticalflowContext flowContext', '    // Lemmylevni 2.0: F5'),
             '    void Setup(ID3D12Device* d) {',
             cut(p, '        D3D12_DESCRIPTOR_RANGE ranges[2]', '    ComPtr<ID3D12Resource> Texture('),
             textures(p),
             cut(p, '    bool RecordFlow(bool realDepth)', '    // Lemmylevni 2.0: the motion engine asked'),
             '    ~Flow() { if (flowCreated) OptiFfxOpticalflowContextDestroy(&flowContext); } }; }']
    (tmp/'product.h').write_text('\n'.join(parts),encoding='utf-8')


def build(tmp, portable=False, edge=False, lab_guide=None, main=HERE/'dispatch.cpp', defines=()):
    from reduction import temporary_sdk
    source=temporary_sdk(SDK,tmp) if portable else SDK
    generate(tmp)
    dxc = sorted((Path(os.environ['WindowsSdkDir'])/'bin').glob('*/x64/dxc.exe'))[-1]
    for entry in ('Fit','Select'):
        subprocess.run([dxc,'-T','cs_6_2','-E',entry,'-O3','-Ges','-Fo',tmp/(entry+'.dxil'),HERE/'camera.hlsl'],check=True)
    project = ET.parse(OPTI/'OptiScaler.vcxproj')
    target, = [el for el in project.iter() if el.tag.endswith('}ClCompile')
               and 'FidelityFX-SDK-v2\\' in el.get('Include', '') and 'ffx_opticalflow.cpp' in el.get('Include', '')]
    def split(raw):
        return [x.replace('$(ProjectDir)', str(OPTI)+'\\').replace('$(IntDir)',str(tmp)+'\\')
                for x in raw.split(';') if x and not x.startswith('%(')]
    sdk_files = split(target.get('Include'))
    inc = ['/I'+s for s in split(target.find('{*}AdditionalIncludeDirectories').text)]
    defs = ['/D'+s for s in split(target.find('{*}PreprocessorDefinitions').text)]
    assert len(sdk_files)==7 and all(Path(f).is_file() for f in sdk_files)
    subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',ROOT/'tools/gen_ffx_opticalflow.ps1',
                    '-SdkDirectory',source,'-OutputDirectory',tmp/'ffx-of'],check=True)
    flags = ['cl','/nologo','/O2','/MD','/D_WINDOWS','/DNDEBUG','/std:c++20','/EHsc','/bigobj','/utf-8','/W2','/c']
    subprocess.run(flags+inc+defs+sdk_files,cwd=tmp,check=True)
    if edge:
        subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',ROOT/'tools/gen-edge-guide.ps1',
                        '-OutputDirectory',tmp],check=True)
        if lab_guide is not None:
            # A second, private bench. Leave product sources and the control executable unchanged.
            shader = tmp/'candidate.hlsl'
            shader.write_text(lab_guide, encoding='utf-8')
            for entry in ('Fit', 'Search', 'Refit', 'Vote', 'Select'):
                subprocess.run([dxc, '-T', 'cs_6_2', '-O3', '-Ges', '-E', entry, '-Fh',
                                tmp/('Edge'+entry+'.h'), '-Vn', 'g_edge'+entry, shader], check=True)
        flags.append('/DTEST_EDGE_GUIDE')
    legacy = OPTI/'legacy_motion/motion'
    files = [main,AMD/'F5Flow.cpp']+[legacy/(s+'_Dx12.cpp') for s in ['OpticalFlow','SceneCut','TrustMask']]
    rest = inc+['/D'+d for d in defines]+['/DNOMINMAX','/I'+str(ROOT),'/I'+str(tmp),'/I'+str(ROOT/'tests/motion')]
    subprocess.run(flags+rest+files,cwd=tmp,check=True)
    objects = sorted(tmp.glob('*.obj'))
    def link(exe, objs):
        subprocess.run(['link','/nologo','/OUT:'+str(exe),*objs,'d3d12.lib','dxgi.lib','dxguid.lib','d3dcompiler.lib',
                        'ole32.lib','user32.lib','advapi32.lib'],cwd=tmp,check=True)
        return exe
    # The same rig with another main file (a variant of the repair): the SDK and the engines are not built again.
    def again(source):
        subprocess.run(flags+rest+[source],cwd=tmp,check=True)
        mains = [o for o in objects if o.stem != Path(main).stem]
        return link(tmp/(Path(source).stem+'.exe'), mains+[tmp/(Path(source).stem+'.obj')])
    return link(tmp/'bench.exe', objects), again
