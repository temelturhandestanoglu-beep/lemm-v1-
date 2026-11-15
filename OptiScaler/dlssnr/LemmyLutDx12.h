#pragma once
#include "LemmyLutControl.h"
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <cstring>
#include <stdexcept>

namespace LemmyLut {
inline constexpr char Shader[]=R"(
Texture2D<float4> picture:register(t0);
ByteAddressBuffer lattice:register(t1);
RWTexture2D<float4> target:register(u0);
struct Layer {uint size,offset,input;float strength;float3 low;float pad0;float3 high;float pad1;};
cbuffer Params:register(b0){uint width,height,count,pad;Layer layers[4];}
float3 LutPoint(uint i,uint off){return asfloat(lattice.Load3(off+i*12));}
float3 grade(float3 c,Layer l){
 float3 v=saturate((c-l.low)/(l.high-l.low))*(l.size-1);
 uint3 a=min((uint3)v,l.size-2);float3 f=v-a;float3 result=0;
 [unroll]for(uint b=0;b<2;++b)[unroll]for(uint g=0;g<2;++g)[unroll]for(uint r=0;r<2;++r){
  uint i=(a.z+b)*l.size*l.size+(a.y+g)*l.size+a.x+r;
  result+=LutPoint(i,l.offset)*(r?f.x:1-f.x)*(g?f.y:1-f.y)*(b?f.z:1-f.z);
 }return result;
}
float srgb(float x){return x<=.0031308?12.92*x:1.055*pow(x,1./2.4)-.055;}
float LutLinear(float x){return x<=.04045?x/12.92:pow((x+.055)/1.055,2.4);}
[numthreads(8,8,1)]void main(uint3 id:SV_DispatchThreadID){
 uint w,h;target.GetDimensions(w,h);if(id.x>=w||id.y>=h)return;
 float4 original=picture.Load(int3(id.xy,0));float3 c=original.rgb;
 if(id.x>=width||id.y>=height||any(isnan(c))||any(isinf(c))){target[id.xy]=original;return;}
 [loop]for(uint i=0;i<count;++i){Layer l=layers[i];float3 a=c;
  if(l.input==1)a=float3(srgb(a.x),srgb(a.y),srgb(a.z));
  float3 b=grade(a,l);
  if(l.input==1)b=float3(LutLinear(b.x),LutLinear(b.y),LutLinear(b.z));
  c=lerp(c,b,l.strength);
 }
 target[id.xy]=float4(clamp(c,-65504,65504),original.a);
}
)";
class Dx12 {
 using Resource=Microsoft::WRL::ComPtr<ID3D12Resource>;
 struct LayerConstants{UINT size,offset,input;float strength;float low[3],pad0;float high[3],pad1;};
 struct Constants{UINT width,height,count=0,pad=0;LayerConstants layers[4]{};};
 static_assert(sizeof(Constants)==208);
 struct Slot{
  Microsoft::WRL::ComPtr<ID3D12Fence> fence;
  Microsoft::WRL::ComPtr<ID3D12DescriptorHeap> heap;
  Microsoft::WRL::ComPtr<ID3D12CommandQueue> queue;
  Resource input,output,upload;
  ID3D12CommandList* recording=nullptr;
  Lease lease;
 };
 std::array<Slot,3> slots;
 Microsoft::WRL::ComPtr<ID3D12Device> device;
 Microsoft::WRL::ComPtr<ID3D12RootSignature> root;
 Microsoft::WRL::ComPtr<ID3D12PipelineState> pipeline;
 Resource upload;std::shared_ptr<const Stack> uploaded;
 std::mutex mutex;
 static bool SameObject(IUnknown* a,IUnknown* b){
  Microsoft::WRL::ComPtr<IUnknown> ai,bi;
  return a&&b&&SUCCEEDED(a->QueryInterface(IID_PPV_ARGS(&ai)))&&
         SUCCEEDED(b->QueryInterface(IID_PPV_ARGS(&bi)))&&ai.Get()==bi.Get();
 }
 static void Check(HRESULT h){if(FAILED(h))throw std::runtime_error("LUT D3D12 hatası "+std::to_string((UINT)h));}
 static void Barrier(ID3D12GraphicsCommandList* c,ID3D12Resource* r,D3D12_RESOURCE_STATES from,D3D12_RESOURCE_STATES to){
  D3D12_RESOURCE_BARRIER b{};b.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;b.Transition={r,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,from,to};c->ResourceBarrier(1,&b);
 }
 void Build(){
  BuildPair(root,pipeline,[&](auto& nextRoot,auto& nextPipeline){
  D3D12_DESCRIPTOR_RANGE ranges[2]={{D3D12_DESCRIPTOR_RANGE_TYPE_SRV,1,0,0,0},{D3D12_DESCRIPTOR_RANGE_TYPE_UAV,1,0,0,1}};
  D3D12_ROOT_PARAMETER p[3]{};
  p[0].ParameterType=D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;p[0].DescriptorTable={2,ranges};
  p[1].ParameterType=D3D12_ROOT_PARAMETER_TYPE_SRV;p[1].Descriptor={1,0};
  p[2].ParameterType=D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;p[2].Constants={0,0,52};
  D3D12_ROOT_SIGNATURE_DESC rd{};rd.NumParameters=3;rd.pParameters=p;
  Microsoft::WRL::ComPtr<ID3DBlob> blob,errors;
  Check(D3D12SerializeRootSignature(&rd,D3D_ROOT_SIGNATURE_VERSION_1,&blob,&errors));
  Check(device->CreateRootSignature(0,blob->GetBufferPointer(),blob->GetBufferSize(),IID_PPV_ARGS(&nextRoot)));
  blob.Reset();errors.Reset();
  Check(D3DCompile(Shader,sizeof(Shader)-1,"Lemmylevni post-NR LUT",nullptr,nullptr,"main","cs_5_1",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&blob,&errors));
  D3D12_COMPUTE_PIPELINE_STATE_DESC pd{};pd.pRootSignature=nextRoot.Get();pd.CS={blob->GetBufferPointer(),blob->GetBufferSize()};
  Check(device->CreateComputePipelineState(&pd,IID_PPV_ARGS(&nextPipeline)));
  });
 }
 Resource MakeOutput(const D3D12_RESOURCE_DESC& original){
  auto d=original;d.Format=original.Format==DXGI_FORMAT_R16G16B16A16_FLOAT?DXGI_FORMAT_R16G16B16A16_FLOAT:DXGI_FORMAT_R32G32B32A32_FLOAT;
  d.Flags=D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;d.MipLevels=1;d.Alignment=0;d.Layout=D3D12_TEXTURE_LAYOUT_UNKNOWN;
  D3D12_HEAP_PROPERTIES hp{};hp.Type=D3D12_HEAP_TYPE_DEFAULT;Resource r;
  Check(device->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&d,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,nullptr,IID_PPV_ARGS(&r)));return r;
 }
 Resource Upload(const Stack& st){
  std::vector<std::array<float,3>> values;for(const auto& l:st.layers)if(Active(l))values.insert(values.end(),l.cube->rgb.begin(),l.cube->rgb.end());
  D3D12_RESOURCE_DESC d{};d.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;d.Width=std::max(size_t(4),values.size()*sizeof(values[0]));d.Height=1;d.DepthOrArraySize=1;d.MipLevels=1;d.SampleDesc.Count=1;d.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
  D3D12_HEAP_PROPERTIES hp{};hp.Type=D3D12_HEAP_TYPE_UPLOAD;Resource r;
  Check(device->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&d,D3D12_RESOURCE_STATE_GENERIC_READ,nullptr,IID_PPV_ARGS(&r)));
  void* p=nullptr;D3D12_RANGE read{0,0};Check(r->Map(0,&read,&p));std::memcpy(p,values.data(),values.size()*sizeof(values[0]));r->Unmap(0,nullptr);return r;
 }
 public:
 explicit Dx12(ID3D12Device* d):device(d){}
 ID3D12Resource* Record(ID3D12GraphicsCommandList* cmd,ID3D12Resource* input,UINT w,UINT h,bool sdr,bool* recordingFailed=nullptr){
  if(recordingFailed)*recordingFailed=false;
  auto st=Controls().Snapshot();if(!input||!cmd||!st->enabled)return input;
  bool active=false;for(auto& l:st->layers)active|=Active(l);
  if(!active){Controls().Status("LUT atlandı: sıfırdan büyük kuvveti olan geçerli bir katman seçin.");return input;}
  if(!sdr){Controls().Status("LUT atlandı: görüntü HDR veya kodlaması bilinmiyor; bu sürüm yalnız SDR destekler.");return input;}
  std::lock_guard lock(mutex);
  auto desc=input->GetDesc();
  if(desc.Dimension!=D3D12_RESOURCE_DIMENSION_TEXTURE2D||desc.DepthOrArraySize!=1||desc.SampleDesc.Count!=1||w>desc.Width||h>desc.Height||
     (desc.Format!=DXGI_FORMAT_R16G16B16A16_FLOAT&&desc.Format!=DXGI_FORMAT_R32G32B32A32_FLOAT&&
      desc.Format!=DXGI_FORMAT_R8G8B8A8_UNORM&&desc.Format!=DXGI_FORMAT_B8G8R8A8_UNORM&&desc.Format!=DXGI_FORMAT_R10G10B10A2_UNORM)){Controls().Status("LUT atlandı: doku düzeni desteklenmiyor.");return input;}
  Slot* available=nullptr;
  for(auto& s:slots)if(s.lease.CanReuse(s.fence?s.fence->GetCompletedValue():0)){available=&s;break;}
  if(!available){Controls().Status("LUT atlandı: kaynak yuvaları GPU tamamlanmasını bekliyor.");return input;}
  auto& s=*available;
  bool began=false;
  try{
   // All allocations and failures happen before changing the command list.
   if(!root)Build();
   if(!s.fence)Check(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&s.fence)));
   if(!s.heap){D3D12_DESCRIPTOR_HEAP_DESC hd{};hd.Type=D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;hd.NumDescriptors=2;hd.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;Check(device->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&s.heap)));}
   if(!s.output||s.output->GetDesc().Width!=desc.Width||s.output->GetDesc().Height!=desc.Height||
      (desc.Format==DXGI_FORMAT_R16G16B16A16_FLOAT)!=(s.output->GetDesc().Format==DXGI_FORMAT_R16G16B16A16_FLOAT))s.output=MakeOutput(desc);
   if(uploaded!=st){auto next=Upload(*st);upload=std::move(next);uploaded=st;}
   s.upload=upload;s.input=input;
   auto cpu=s.heap->GetCPUDescriptorHandleForHeapStart();
   D3D12_SHADER_RESOURCE_VIEW_DESC srv{};srv.Format=desc.Format;srv.ViewDimension=D3D12_SRV_DIMENSION_TEXTURE2D;srv.Shader4ComponentMapping=D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;srv.Texture2D.MipLevels=1;
   device->CreateShaderResourceView(input,&srv,cpu);cpu.ptr+=device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
   D3D12_UNORDERED_ACCESS_VIEW_DESC uav{};uav.Format=s.output->GetDesc().Format;uav.ViewDimension=D3D12_UAV_DIMENSION_TEXTURE2D;device->CreateUnorderedAccessView(s.output.Get(),nullptr,&uav,cpu);
   Constants constants{};constants.width=w;constants.height=h;UINT offset=0;
   for(const auto& l:st->layers)if(Active(l)&&constants.count<4){auto& v=constants.layers[constants.count++];v.size=l.cube->size;v.offset=offset;v.input=l.input;v.strength=std::clamp(l.strength,0.f,1.f);std::copy(l.cube->low.begin(),l.cube->low.end(),v.low);std::copy(l.cube->high.begin(),l.cube->high.end(),v.high);offset+=UINT(l.cube->rgb.size()*12);}
   s.recording=cmd;s.lease.Recorded();s.queue.Reset();
   began=true;
   Barrier(cmd,s.output.Get(),D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
   ID3D12DescriptorHeap* heaps[]={s.heap.Get()};cmd->SetDescriptorHeaps(1,heaps);cmd->SetComputeRootSignature(root.Get());cmd->SetPipelineState(pipeline.Get());
   cmd->SetComputeRootDescriptorTable(0,s.heap->GetGPUDescriptorHandleForHeapStart());cmd->SetComputeRootShaderResourceView(1,s.upload->GetGPUVirtualAddress());cmd->SetComputeRoot32BitConstants(2,52,&constants,0);
   cmd->Dispatch((UINT(desc.Width)+7)/8,(desc.Height+7)/8,1);
   Barrier(cmd,s.output.Get(),D3D12_RESOURCE_STATE_UNORDERED_ACCESS,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
   Controls().Status("LUT komutları kaydedildi. Bu derlemenin gerçek GPU görüntü çıktısı doğrulanmadı.");return s.output.Get();
  }catch(const std::exception& e){if(recordingFailed)*recordingFailed=began;Controls().Status(e.what());return input;}
 }
 void Submitted(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists){
  if(!q||!lists)return;std::lock_guard lock(mutex);
  for(auto& s:slots)if(s.recording&&!s.lease.reset&&!s.lease.poisoned){
   bool match=false;for(UINT i=0;i<n;i++)match|=lists[i]==s.recording;if(!match)continue;
   // Submission has already happened. A second queue's higher fence value
   // cannot prove the first queue finished; retain, never overwrite its owner.
   // This fail-closed retirement guard does not add cross-queue replay support.
   if(s.queue&&!SameObject(q,s.queue.Get())){
    s.lease.poisoned=true;
    Controls().Status("LUT başka kuyrukta yeniden yürütüldü; tamamlanma kanıtı yok, kaynaklar tutuluyor.");
    continue;
   }
   s.queue=q;
   // A fresh monotonically increasing value is needed on every reuse. A failed Signal poisons this slot.
   uint64_t completed=s.fence->GetCompletedValue();
   uint64_t value=std::max(completed,s.lease.target);
   if(completed==UINT64_MAX||value>=UINT64_MAX-1){s.lease.poisoned=true;continue;}
   const bool signaled=SUCCEEDED(q->Signal(s.fence.Get(),value+1));
   s.lease.Signal(value+1,signaled);
   if(!signaled)Controls().Status("LUT Signal başarısız; kaynaklar süreç kapanana kadar tutuluyor.");
  }
 }
 // The external owner failed to establish any submission-retirement proof.
 // Never let a subsequent reset or successful private fence recycle this slot.
 void Poison(ID3D12CommandList* list){
  if(!list)return;std::lock_guard lock(mutex);
  for(auto& s:slots)if(s.recording==list)s.lease.poisoned=true;
  Controls().Status("Sahip Signal başarısız; LUT kaynakları süreç kapanana kadar tutuluyor.");
 }
 void Reset(ID3D12CommandList* list,bool succeeded){
  if(!succeeded||!list)return;std::lock_guard lock(mutex);
  for(auto& s:slots)if(s.recording==list)s.lease.Reset(true);
 }
 // Instances are intentionally process-lifetime: never destroy resources behind an unsubmitted list or failed signal.
};
}
