#pragma once
#include "NrCaptureIO.h"
#include "NrCaptureUI.h"
#include <d3d12.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <json.hpp>
#include <thread>
#include <memory>
namespace Lemmylevni::NrCapture {
class Dx12 {
 template<class T>using Ptr=Microsoft::WRL::ComPtr<T>;
 struct Shot {Ptr<ID3D12Resource> readback,source;D3D12_PLACED_SUBRESOURCE_FOOTPRINT footprint{};TextureHeader header{};std::uint64_t allocation=0;};
 struct Frame {DiskHeader header{};LmxxfNrFrameInfo parameters{};MochizukiNrControls controls{};MochizukiNrInfo info{};std::array<Shot,4> shots;};
 struct Run {
  Ptr<ID3D12Device> device;Ptr<ID3D12Fence> fence;Ptr<IUnknown> queueIdentity;Ptr<ID3D12CommandQueue> queue;
  std::array<Frame,MaxFrames> frames;Budget budget;Evidence evidence;unsigned count=0;std::uint64_t target=0;
  bool inputRecorded=false,outputRecorded=false,poisoned=false;std::atomic<int> finished{0};
  std::filesystem::path directory,runtime;unsigned flags=0;float exposure=1;
 };
 std::shared_ptr<Run> run;
 static void Barrier(ID3D12GraphicsCommandList* cmd,ID3D12Resource* resource,D3D12_RESOURCE_STATES from,D3D12_RESOURCE_STATES to){
  if(from==to)return;D3D12_RESOURCE_BARRIER b{};b.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;b.Transition={resource,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,from,to};cmd->ResourceBarrier(1,&b);
 }
 static bool Allocate(Run& r,Shot& shot,ID3D12Resource* source){
  if(!source)return true;auto d=source->GetDesc();auto pixel=PixelBytes(d.Format);
  if(!pixel||d.Dimension!=D3D12_RESOURCE_DIMENSION_TEXTURE2D||!d.Width||!d.Height||d.Width>16384||d.Height>16384||d.SampleDesc.Count!=1||d.DepthOrArraySize!=1||d.MipLevels!=1)return false;
  Ptr<IUnknown> expected,actual;r.device.As(&expected);if(FAILED(source->GetDevice(IID_PPV_ARGS(&actual)))||actual.Get()!=expected.Get())return false;
  UINT rows=0;UINT64 rowBytes=0,bytes=0;r.device->GetCopyableFootprints(&d,0,1,0,&shot.footprint,&rows,&rowBytes,&bytes);
  if(rows!=d.Height||rowBytes!=d.Width*pixel||!r.budget.Take(bytes))return false;
  shot.header={UINT(d.Width),d.Height,UINT(d.Format),UINT(rowBytes),rowBytes*rows};shot.allocation=bytes;
  D3D12_HEAP_PROPERTIES heap{};heap.Type=D3D12_HEAP_TYPE_READBACK;
  D3D12_RESOURCE_DESC buffer{};buffer.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;buffer.Width=bytes;buffer.Height=1;buffer.DepthOrArraySize=1;buffer.MipLevels=1;buffer.SampleDesc.Count=1;buffer.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
  if(FAILED(r.device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&buffer,D3D12_RESOURCE_STATE_COPY_DEST,nullptr,IID_PPV_ARGS(&shot.readback))))return false;
  shot.source=source;return true;
 }
 static void Copy(ID3D12GraphicsCommandList* cmd,Shot& shot,D3D12_RESOURCE_STATES state){
  if(!shot.source)return;Barrier(cmd,shot.source.Get(),state,D3D12_RESOURCE_STATE_COPY_SOURCE);
  D3D12_TEXTURE_COPY_LOCATION a{},b{};a.pResource=shot.source.Get();a.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
  b.pResource=shot.readback.Get();b.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;b.PlacedFootprint=shot.footprint;
  cmd->CopyTextureRegion(&b,0,0,0,&a,nullptr);Barrier(cmd,shot.source.Get(),D3D12_RESOURCE_STATE_COPY_SOURCE,state);
 }
 static void Write(std::shared_ptr<Run> r) noexcept {
  try {
   HANDLE event=CreateEventW(nullptr,FALSE,FALSE,nullptr);Require(event!=nullptr,"GPU kayıt olayı oluşturulamadı");
   const bool waited=SUCCEEDED(r->fence->SetEventOnCompletion(r->target,event))&&WaitForSingleObject(event,10000)==WAIT_OBJECT_0;CloseHandle(event);
   Require(waited&&Completed(r->fence->GetCompletedValue(),r->target),"Kayıt GPU tamamlanması doğrulanamadı; kaynaklar korunuyor");
   Status("GPU kopyaları tamamlandı; kayıt dosyaları yazılıyor.");
   auto parent=r->directory/"nr-kayit-136";std::filesystem::create_directories(parent);
   auto folder=parent/(std::to_string(GetCurrentProcessId())+"-"+std::to_string(GetTickCount64()));
   Require(std::filesystem::create_directory(folder),"Yeni kayıt klasörü oluşturulamadı");
   nlohmann::json manifest={{"schema",1},{"product_version","1.4.0"},{"complete",true},{"frames",MaxFrames},{"history_reset_first",true},
     {"scope","NR çalışma zamanı girdileri ve model çıktısı; son görüntü, FG ve fiziksel sunum kaydı değildir"},
     {"runtime_sha256",Sha256File(r->runtime)},{"files",nlohmann::json::array()}};
   for(unsigned i=0;i<MaxFrames;++i){auto& frame=r->frames[i];const auto file=folder/FrameName(i);
    std::ofstream out(file,std::ios::binary);Require(bool(out),"Kayıt dosyası açılamadı");
    out.write(reinterpret_cast<const char*>(&frame.header),sizeof(frame.header));out.write(reinterpret_cast<const char*>(&frame.parameters),sizeof(frame.parameters));
    out.write(reinterpret_cast<const char*>(&frame.controls),sizeof(frame.controls));out.write(reinterpret_cast<const char*>(&frame.info),frame.header.infoBytes);
    for(auto& shot:frame.shots)if(shot.readback){
     void* data=nullptr;D3D12_RANGE read{0,SIZE_T(shot.allocation)};Require(SUCCEEDED(shot.readback->Map(0,&read,&data))&&data,"Tamamlanmış kayıt okunamadı");
     for(unsigned row=0;row<shot.header.height;++row)out.write(static_cast<const char*>(data)+shot.footprint.Offset+std::size_t(row)*shot.footprint.Footprint.RowPitch,shot.header.rowBytes);
     D3D12_RANGE written{0,0};shot.readback->Unmap(0,&written);shot.source.Reset();shot.readback.Reset();
    }
    out.close();Require(bool(out),"Kayıt dosyası tamamlanamadı; disk alanını kontrol edin");
    manifest["files"].push_back({{"name",FrameName(i)},{"bytes",std::filesystem::file_size(file)},{"sha256",Sha256File(file)}});
   }
   auto temp=folder/"manifest.json.tmp";std::ofstream out(temp,std::ios::binary);out<<manifest.dump(2);out.close();Require(bool(out),"Kayıt bildirimi yazılamadı");std::filesystem::rename(temp,folder/"manifest.json");
   Status("Kayıt tamamlandı: "+folder.string());r->finished.store(1,std::memory_order_release);Busy=false;
  }catch(const std::exception& e){Status(std::string("Kayıt tamamlanamadı: ")+e.what());r->finished.store(-1,std::memory_order_release);Unavailable=true;Busy=false;}
 }
 public:
 // Owner intentionally lives with the NR host. A poisoned/uncertain recording
 // retains its resources and rejects further captures instead of reusing them.
 bool BeforeFrame(ID3D12Device* device,const std::filesystem::path& directory,const std::filesystem::path& runtime,unsigned flags){
  if(Requested.exchange(false)){
   if(run&&(run->finished.load()!=1)){Status("Önceki kaydın kaynakları henüz serbest değil; yeni kayıt başlatılamadı.");Busy=false;return false;}
   auto next=std::make_shared<Run>();next->device=device;next->directory=directory;next->runtime=runtime;next->flags=flags;
   if(FAILED(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&next->fence)))){Status("Kayıt fence'i oluşturulamadı.");Busy=false;return false;}
   run=std::move(next);Status("Kayıt alınıyor; bu sırada hız ölçümü karşılaştırılmamalı.");
  }
  return run&&!run->poisoned&&run->finished.load()==0&&run->count<MaxFrames&&run->count==0;
 }
 bool Active()const{return run&&!run->poisoned&&run->finished.load()==0&&run->count<MaxFrames;}
 void Fail(const char* reason) noexcept {if(run){run->poisoned=true;Unavailable=true;Busy=false;try{Status(reason);}catch(...){}}}
 template<class F> void Attempt(F&& action) noexcept {try{action();}catch(...){Fail("Kayıt işlemi durduruldu; oyun karesi değiştirilmedi, kayıt kaynakları korunuyor.");}}
 void Inputs(ID3D12GraphicsCommandList* cmd,const LmxxfNrFrameInfo& f,const MochizukiNrControls& controls,float exposure,ID3D12Resource* output){
  if(!Active())return;auto& r=*run;if(r.inputRecorded){Fail("Önceki kayıt gönderilmedi; kaynaklar korunuyor.");return;}
  auto& v=r.frames[r.count];Initialise(v.header);v.header.index=r.count;v.header.frameInfoBytes=sizeof(f);v.header.controlsBytes=sizeof(controls);v.header.infoBytes=sizeof(v.info);v.header.createFlags=r.flags;v.header.exposure=exposure;v.header.capturedAt=GetTickCount64();
  v.parameters=Clean(f);v.controls=controls;
  Ptr<IDXGIFactory4> factory;Ptr<IDXGIAdapter1> adapter;DXGI_ADAPTER_DESC1 desc{};
  if(SUCCEEDED(CreateDXGIFactory1(IID_PPV_ARGS(&factory)))&&SUCCEEDED(factory->EnumAdapterByLuid(r.device->GetAdapterLuid(),IID_PPV_ARGS(&adapter)))&&SUCCEEDED(adapter->GetDesc1(&desc))){v.header.vendor=desc.VendorId;v.header.device=desc.DeviceId;}
  ID3D12Resource* sources[]={static_cast<ID3D12Resource*>(f.color),static_cast<ID3D12Resource*>(f.motion),static_cast<ID3D12Resource*>(f.depth),output};
  for(unsigned i=0;i<4;++i)if(!Allocate(r,v.shots[i],sources[i])){Fail("Kayıt biçimi, cihazı veya 512 MiB sınırı uygun değil; oyun ayarları değiştirilmedi.");return;}
  for(unsigned i=0;i<4;++i)v.header.texture[i]=v.shots[i].header;
  if(!ValidHeader(v.header,r.count)||!CleanParameters(v.parameters)||f.color_width!=v.header.texture[0].width||f.color_height!=v.header.texture[0].height||(!r.count&&!f.reset)){Fail("Kayıt parametreleri doğrulanamadı.");return;}
  Copy(cmd,v.shots[0],D3D12_RESOURCE_STATES(f.color_state));Copy(cmd,v.shots[1],D3D12_RESOURCE_STATES(f.motion_state));Copy(cmd,v.shots[2],D3D12_RESOURCE_STATES(f.depth_state));r.inputRecorded=true;
 }
 void Outputs(ID3D12GraphicsCommandList* cmd){if(Active()&&run->inputRecorded){Copy(cmd,run->frames[run->count].shots[3],D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);run->outputRecorded=true;}}
 void Submitted(ID3D12CommandQueue* queue,const MochizukiNrInfo& info,bool accepted){
  if(!Active()||!run->inputRecorded)return;auto& r=*run;Ptr<IUnknown> identity;
  if(!r.outputRecorded||!queue||FAILED(queue->QueryInterface(IID_PPV_ARGS(&identity)))||(r.queueIdentity&&identity.Get()!=r.queueIdentity.Get())){Fail("Kayıt komutlarının kuyruk eşliği doğrulanamadı; kaynaklar korunuyor.");return;}
  r.queue=queue;r.queueIdentity=identity;
  if(FAILED(queue->Signal(r.fence.Get(),++r.target))){Fail("Kayıt Signal başarısız; kaynaklar korunuyor.");return;}
  auto& v=r.frames[r.count];
  if(!CaptureInfo(v.header,v.info,info)||info.building||info.failed||!r.evidence.Observe(v.parameters.frame_id,info.fast_frame_id,accepted&&info.fast_real_passes>0,
       (info.model_identity_flags&MOCHIZUKI_NR_MODEL_BASE_PINNED)!=0,info.model_sha256,info.model_generation)){
   Fail("Kayıt sırasında model değişti veya gerçek NR geçişi doğrulanamadı; tamamlanmış kayıt üretilmedi.");return;
  }
  ++r.count;r.inputRecorded=r.outputRecorded=false;Status("Kaydedilen NR karesi: "+std::to_string(r.count)+" / 8");
  if(r.count==MaxFrames){HMODULE module=nullptr;GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_PIN,reinterpret_cast<LPCWSTR>(&Write),&module);try{std::thread(Write,run).detach();}catch(...){Fail("Kayıt yazıcısı başlatılamadı; kaynaklar korunuyor.");}}
 }
};
}
