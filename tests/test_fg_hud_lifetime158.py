"""Run both D3D12 presentation paths and inject resize failures into their copy allocators."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
source = root / 'OptiScaler'
def method(path, signature):
    text = path.read_text()
    start = text.index(signature)
    return text[start:text.index('\n}', start) + 2]

def hud_present(path, signature):
    body = method(path, signature)
    return body[body.index('    if (Config::Instance()->FGDrawUIOverFG'):body.index('    if (IsActive() && !IsPaused())')]

functions = '\n'.join([
    'bool presentAnr(){int fIndex=0;'+hud_present(source/'framegen/dlssg/DLSSG_Dx12.cpp','bool DLSSG_Dx12::PresentWithToken(')+'return true;}',
    'bool presentXe(){int fIndex=0;'+hud_present(source/'framegen/xefg/XeFG_Dx12.cpp','bool XeFG_Dx12::Present(const xefg::FrameKey&')+'return true;}',
])
fixture = r"""
#include <array>
#include <cstdint>
#include <cstdio>
#include <map>
#include <memory>
#include <optional>
#define LOG_DEBUG(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_INFO(...) ((void)0)
struct Setting{bool v;bool value_or_default()const{return v;}};
struct Config{Setting FGDrawUIOverFG{true},FGUIPremultipliedAlpha{false};
static Config* Instance(){static Config c;return &c;}};
enum class FG_ResourceValidity{UntilPresent,UntilPresentFromDispatch,ValidNow};
enum class FG_ResourceType{UIColor};
using UINT=unsigned; using D3D12_RESOURCE_STATES=int;
constexpr int D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET=1, D3D12_RESOURCE_STATE_COPY_DEST=2, D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE=4;
using uint64_t=std::uint64_t;using uint32_t=std::uint32_t;
using DXGI_FORMAT=int;using HRESULT=int;using UINT64=uint64_t;using D3D12_RESOURCE_FLAGS=int;
constexpr int DXGI_FORMAT_UNKNOWN=0,S_OK=0,D3D12_HEAP_FLAG_NONE=0,D3D12_HEAP_TYPE_DEFAULT=0,D3D12_TEXTURE_LAYOUT_UNKNOWN=0;
constexpr int D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS=8,DXGI_FORMAT_R32_FLOAT=12;
struct D3D12_HEAP_PROPERTIES{};using D3D12_HEAP_FLAGS=int;
D3D12_HEAP_PROPERTIES CD3DX12_HEAP_PROPERTIES(int){return {};}
struct Desc{unsigned long long Width;int Height=720,Format=1,Flags=0,MipLevels=1,Alignment=0,Layout=0;};
struct ID3D12Resource{int width=0,actual=0;Desc GetDesc(){return {static_cast<unsigned>(width)};}
 int GetHeapProperties(D3D12_HEAP_PROPERTIES*,int*){return S_OK;} void SetName(const wchar_t*){} void Release(){delete this;}};
bool failAlloc=false;
struct ID3D12Device{int CreateCommittedResource(D3D12_HEAP_PROPERTIES*,int,Desc* d,int state,void*,ID3D12Resource** out){
 if(failAlloc){*out=nullptr;return 1;}*out=new ID3D12Resource{int(d->Width),state};return S_OK;}};
struct ID3D12GraphicsCommandList{};
namespace DeferredRelease{void Release(ID3D12Resource*& r){delete r;r=nullptr;}}
// Native owner reservation/release is exercised with the real registry in
// test_shader_helper_lifetime103.py; this boundary preserves allocation failures.
template<class T,class Create>int CreateShaderOwned(T**,Create create){return create();}
template<class T>bool ReleaseShaderOwned(T*& r){if(r)r->Release();r=nullptr;return true;}
// This fixture tests transactional allocation and presentation, not GPU retirement.
// The real quarantine body and its retained COM references have a separate test.
namespace GpuCopyRetirement103{bool CanReuse(ID3D12Resource*){return true;}bool Retire(ID3D12Resource*& r){DeferredRelease::Release(r);return true;}struct Replacement{Replacement(ID3D12Resource*,ID3D12Device*,const Desc&){}explicit operator bool()const{return true;}bool Publish(ID3D12Resource*& target,ID3D12Resource* value){Retire(target);target=value;return true;}};}
#define IID_PPV_ARGS(x) x
#define LOG_ERROR(...) ((void)0)
struct RuiRegion{UINT left=0,top=0;UINT64 width=0;UINT height=0,targetLeft=0,targetTop=0;};
int _width=1920,_height=720;
std::optional<UINT> _interpolationLeft[1],_interpolationTop[1];
struct ColorArea{UINT left=0,top=0,width=1920,height=720; bool Matches(UINT64 w,UINT h)const{return w==width&&h==height;}};
ColorArea DisplayRegion(){return {};}
ColorArea ColorRegion(int){return {};}
struct{bool uiPremultiplied=false;} _admissionSlots[1];
struct IDXGISwapChain3{};struct UIDesc{int* resource=nullptr;int* copy=nullptr; int state=0;
 int* GetResource(){return copy?copy:resource;}FG_ResourceValidity validity=FG_ResourceValidity::UntilPresent; UINT left=0,top=0,width=1920,height=720;};
using UIMap=std::map<FG_ResourceType,UIDesc>;
std::array<UIMap,1> _frameResources;
struct Locked{UIDesc* ptr;explicit operator bool()const{return ptr!=nullptr;}UIDesc* operator->(){return ptr;}};
Locked GetResource(FG_ResourceType type,int i){auto& map=_frameResources[i];return {map.count(type)?&map.at(type):nullptr};}
ID3D12Device _device;IDXGISwapChain3* _swapChain=nullptr;
bool _noUi[1]={true};bool initOk=true,drawOk=true;
int covered=0,draws=0,badDraws=0,initCount=0;
ID3D12GraphicsCommandList list;
struct PresentDrawResources{};struct{PresentDrawResources r;PresentDrawResources& Resources(){return r;} ID3D12GraphicsCommandList* Get(UINT* slot=nullptr){if(slot)*slot=0;return &list;} int canceled=0; void CancelEmpty(){++canceled;}} scCommands;
struct IFGFeature_Dx12 {
 bool CreateBufferResource(ID3D12Device*,ID3D12Resource*,int,ID3D12Resource**,bool=false,bool=false);
};
struct Shader_Dx12 {
 static bool CreateBufferResource(ID3D12Device*,ID3D12Resource*,int,ID3D12Resource**,int,uint64_t=0,uint32_t=0,DXGI_FORMAT=0
 BASE_STATE_PARAM);
};
struct RUI_Dx12:Shader_Dx12{
 bool pm=false,init=true;
 RUI_Dx12(const char*,ID3D12Device&,bool value):pm(value),init(initOk){++initCount;}
 bool IsPreMultipliedAlpha()const{return pm;}bool IsInit()const{return init;}
 bool Dispatch(IDXGISwapChain3*,ID3D12GraphicsCommandList*,int* pixel,int,UINT=0,RuiRegion={},PresentDrawResources& =scCommands.r){if(!drawOk)return false;if(!init||!pixel){++badDraws;return false;}covered=*pixel;++draws;return true;}

};
std::unique_ptr<RUI_Dx12> _renderUI;
"""
driver = r"""
int main(){
 int presentErrors=0;
 {
   IFGFeature_Dx12 fg;ID3D12Resource input{1920,0};ID3D12Resource* target=nullptr;
   if(!fg.CreateBufferResource(&_device,&input,2,&target))return 2;
   auto previous=target;input.width=1280;failAlloc=true;
   if(fg.CreateBufferResource(&_device,&input,2,&target)||target!=previous){
      std::printf("resize_allocation_failure_lost_last_valid_copy=1\n");return 3;}
   failAlloc=false;
   if(!fg.CreateBufferResource(&_device,&input,2,&target)||!target||target->width!=1280)return 4;
   DeferredRelease::Release(target);
 }
 {
   ID3D12Resource input{1920,0}; ID3D12Resource* target=nullptr; int tracked=0;
   if(!Shader_Dx12::CreateBufferResource(&_device,&input,2,&target,0,0,0,0,&tracked))return 5;
   auto previous=target; input.width=1280; tracked=4; failAlloc=true;
   if(Shader_Dx12::CreateBufferResource(&_device,&input,2,&target,0,0,0,0,&tracked) || target!=previous || tracked!=4){
     std::puts("shader_resize_allocation_failure_lost_last_valid_texture_or_state=1");return 6;}
   failAlloc=false;
   if(!Shader_Dx12::CreateBufferResource(&_device,&input,2,&target,0,0,0,0,&tracked)||target->width!=1280||tracked!=2)return 7;
   DeferredRelease::Release(target);
 }
 for(auto present:{presentAnr,presentXe}){
   _renderUI.reset();int pixel=0;UIDesc ui{&pixel};auto& resources=_frameResources[0];
   resources.clear();resources[FG_ResourceType::UIColor]=ui;
   for(int i=0;i<12;i++){
     Config::Instance()->FGUIPremultipliedAlpha.v=(i/2)%2;
     Config::Instance()->FGDrawUIOverFG.v=i!=8;
     _admissionSlots[0].uiPremultiplied=Config::Instance()->FGUIPremultipliedAlpha.v;
     resources[FG_ResourceType::UIColor].validity=i%2?FG_ResourceValidity::UntilPresent:FG_ResourceValidity::UntilPresentFromDispatch;
     if(i==6)resources.clear();
     pixel=i+1; const int start=draws;
     const bool shouldDraw=i!=6&&i!=8;
     if(!present()||draws-start!=int(shouldDraw)||(shouldDraw&&covered!=pixel))++presentErrors;
     resources[FG_ResourceType::UIColor]=ui;
   }
 }
 {
   int pixel=5;
   _frameResources[0][FG_ResourceType::UIColor]=UIDesc{&pixel};
   drawOk=false; const int canceled=scCommands.canceled;
   if(presentAnr() || scCommands.canceled!=canceled+1){
      std::puts("ANR advanced after rejected manual HUD");return 8;}
 }
 std::printf("present_frames=24 missed_or_wrong=%d invalid_draws=%d\n",presentErrors,badDraws);
 return (presentErrors||badDraws)?1:0;
}
"""
with tempfile.TemporaryDirectory() as name:
    folder=Path(name)
    cpp=folder/'hud.cpp'
    allocator = method(source/'shaders/Shader_Dx12.cpp','bool Shader_Dx12::CreateBufferResource(')
    extra = ', D3D12_RESOURCE_STATES* = nullptr' if 'D3D12_RESOURCE_STATES* createdState' in allocator else ''
    frame_allocator = method(source/'framegen/IFGFeature_Dx12.cpp', 'bool IFGFeature_Dx12::CreateBufferResource(')
    cpp.write_text(fixture.replace('BASE_STATE_PARAM',extra)+allocator+frame_allocator+functions+driver)
    exe=folder/'hud'
    subprocess.run(['g++','-std=c++20','-O2',str(cpp),'-o',str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
