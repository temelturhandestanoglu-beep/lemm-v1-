"""Compile the runtime shader creation section, retaining COM ownership semantics."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "OptiScaler/shaders/render_ui/RUI_Dx12.cpp").read_text()
body = source[source.index("    // Compile shaders"):source.index("    _init = InitHeaps")]
if "bool RUI_Dx12::EnsurePipeline" in source:
    start = source.index("bool RUI_Dx12::EnsurePipeline")
    body = source[start:source.index("\n}", start)+2]
    signature = body[:body.index("\n{")].replace("RUI_Dx12::", "")
else:
    body = "bool RUI_Dx12::EnsurePipeline(int format){bool preMultipliedAlpha=_pm; D3D12Device* InDevice=_device; struct {struct {int Format;} BufferDesc;} scDesc{{format}};"+body.replace("return;", "return false;")+"return true;}"
    signature = "bool EnsurePipeline(int format)"
fixture = r"""
#include <climits>
#include <cstdio>
#include <string>
#include <utility>
using UINT = unsigned;
using DXGI_FORMAT=int;
constexpr int S_OK=0, FALSE=0,D3D12_DEFAULT=0,D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE=0;
#define LOG_ERROR(...) ((void)0)
#define IID_PPV_ARGS(x) x
int alive=0,compiled=0;
struct ID3DBlob{ID3DBlob(){++alive;++compiled;}void Release(){--alive;delete this;}
 const void* GetBufferPointer()const{return this;}size_t GetBufferSize()const{return 8;}};
template<class T>struct ComPtr{T* p=nullptr;~ComPtr(){if(p)p->Release();}void Attach(T* q){p=q;}T* operator->()const{return p;}
 bool operator!=(std::nullptr_t)const{return p!=nullptr;}};
struct Pso{void Release(){delete this;}};
namespace DeferredRelease{void Release(Pso*& p){if(p)p->Release();p=nullptr;}}
// The isolated PSO/compiler fixture excludes the separately tested native
// ownership registry; native HRESULT and original-ref transfer stay observable.
template<class T,class Create>int CreateShaderOwned(T**,Create create){return create();}
template<class T>bool ReleaseShaderOwned(T*& p){if(p)p->Release();p=nullptr;return true;}
struct Bytecode{const void* p;size_t size;};using CD3DX12_SHADER_BYTECODE=Bytecode;
struct Depth{bool DepthEnable;Depth(int){}};using CD3DX12_DEPTH_STENCIL_DESC=Depth;
using CD3DX12_BLEND_DESC=int;using CD3DX12_RASTERIZER_DESC=int;
struct D3D12_GRAPHICS_PIPELINE_STATE_DESC{void* pRootSignature;Bytecode VS,PS;int BlendState,RasterizerState;Depth DepthStencilState{0};
 unsigned SampleMask;int PrimitiveTopologyType,NumRenderTargets,RTVFormats[1];struct{int Count,Quality;}SampleDesc;};
struct D3D12Device{bool fail=false;int calls=0;
 int CreateGraphicsPipelineState(D3D12_GRAPHICS_PIPELINE_STATE_DESC* p,Pso** result){
 ++calls;if(fail){*result=nullptr;return -1;}*result=new Pso;return 0;}};
using ID3D12PipelineState=Pso;
const char render_ui_VS_cso[]="a",render_ui_PS_cso[]="b",render_ui_pm_VS_cso[]="c",render_ui_pm_PS_cso[]="d";
std::string ruiCode="premult",ruipmCode="straight";
ID3DBlob* CompileShader(const char*,const char*,const char*){return new ID3DBlob;}
struct Flag{bool value=false;bool value_or_default()const{return value;}};
struct Config{Flag UsePrecompiledShaders;static Config* Instance(){static Config c;return &c;}};
struct Shader_Dx12{static int TranslateTypelessFormats(int format){return format;}};
struct RUI_Dx12:Shader_Dx12{bool _pm=false;void* _rootSignature=nullptr;
 D3D12Device* _device;Pso* _pipelineState=nullptr;int _pipelineFormat=0;SIG;
 ~RUI_Dx12(){DeferredRelease::Release(_pipelineState);}};
BODY
int main(){D3D12Device device;int errors=0;
 for(int i=0;i<12;++i){RUI_Dx12 ui;ui._device=&device;ui._pm=i%2;device.fail=i%3==0;
   if(ui.EnsurePipeline(28)==device.fail)++errors;}
 std::printf("runtime compiles=%d live shader blobs=%d errors=%d\n",compiled,alive,errors);
 return alive!=0||errors!=0;}
"""
with tempfile.TemporaryDirectory() as tmp:
    cpp=Path(tmp)/"pipeline.cpp"
    cpp.write_text(fixture.replace("SIG", signature).replace("BODY", body))
    exe=cpp.with_suffix("")
    subprocess.run(["g++","-std=c++20",str(cpp),"-o",str(exe)],check=True)
    raise SystemExit(subprocess.run([exe]).returncode)
