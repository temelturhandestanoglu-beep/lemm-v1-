// Isolated Windows/WARP lifecycle fixture. No private model, game, or product binary.
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <d3d12sdklayers.h>
#include <dxgi1_6.h>
#include <dxgidebug.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cstring>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

using Microsoft::WRL::ComPtr;
using Clock=std::chrono::steady_clock;
static std::atomic<unsigned> liveSerious{0};
static void Check(bool ok,const char* message) { if(!ok) throw std::runtime_error(message); }
static void Hr(HRESULT hr,const char* where) {
 if(FAILED(hr)) {std::fprintf(stderr,"CALL_FAILED %s 0x%08lx\n",where,(unsigned long)hr);throw std::runtime_error(where);}
}
static void CALLBACK Live(D3D12_MESSAGE_CATEGORY,D3D12_MESSAGE_SEVERITY severity,D3D12_MESSAGE_ID id,LPCSTR message,void*) {
 if(severity>D3D12_MESSAGE_SEVERITY_ERROR) return;
 ++liveSerious;
 std::fprintf(stderr,"D3D12_SERIOUS %u %s\n",unsigned(id),message ? message : "");
 std::fflush(stderr);
}
struct Report {
 std::ofstream events;
 std::uint64_t seq=0, opensA=0, opensB=0, retiresA=0, retiresB=0;
 std::uint64_t presentsA=0, presentsB=0, resizeA=0, resizeB=0, waits=0, bAfterRetire=0, gpuChecks=0;
 explicit Report(const std::string& path):events(path,std::ios::binary|std::ios::trunc){Check(events.good(),"open event file");}
 void Log(const char* op,char id,unsigned gen,std::uint64_t queue,unsigned cycle,unsigned width,unsigned height,
          std::uint64_t submitted,std::uint64_t completed) {
  events<<"{\"seq\":"<<(++seq)<<",\"op\":\""<<op<<"\",\"chain\":\""<<id
        <<"\",\"gen\":"<<gen<<",\"queue\":"<<queue<<",\"cycle\":"<<cycle
        <<",\"width\":"<<width<<",\"height\":"<<height
        <<",\"submitted\":"<<submitted<<",\"completed\":"<<completed<<"}\n";
  Check(events.good(),"write event");
 }
};
struct Native {
 ComPtr<IDXGIInfoQueue> dxgi;
 ComPtr<IDXGIFactory4> factory;
 ComPtr<ID3D12Device> device;
 ComPtr<ID3D12InfoQueue> info;
 ComPtr<ID3D12InfoQueue1> callback;
 DWORD cookie=0;
 bool registered=false, callbackEver=false, filterApplied=false, debugEnabled=false, d3dFilterApplied=false;
 HWND unused=nullptr;
 WNDCLASSEXW wc{};
 Native(){
  ComPtr<ID3D12Debug> debug;
  const auto dhr=D3D12GetDebugInterface(IID_PPV_ARGS(&debug));
  if(SUCCEEDED(dhr)){ debug->EnableDebugLayer();debugEnabled=true; }
  Hr(DXGIGetDebugInterface1(0,IID_PPV_ARGS(&dxgi)),"DXGI debug queue");
  DXGI_INFO_QUEUE_MESSAGE_SEVERITY allowed[]={DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION,DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR};
  DXGI_INFO_QUEUE_FILTER filter{};
  filter.AllowList.NumSeverities=2;filter.AllowList.pSeverityList=allowed;
  Hr(dxgi->AddStorageFilterEntries(DXGI_DEBUG_ALL,&filter),"DXGI storage severity filter");
  SIZE_T filterSize=0;
  Hr(dxgi->GetStorageFilter(DXGI_DEBUG_ALL,nullptr,&filterSize),"DXGI filter size");
  Check(filterSize>=sizeof(DXGI_INFO_QUEUE_FILTER) && filterSize<=65536,"invalid filter size");
  std::vector<BYTE> bytes(filterSize);
  auto* read=reinterpret_cast<DXGI_INFO_QUEUE_FILTER*>(bytes.data());
  Hr(dxgi->GetStorageFilter(DXGI_DEBUG_ALL,read,&filterSize),"DXGI filter readback");
  bool hasError=false,hasCorruption=false;
  for(UINT i=0;i<read->AllowList.NumSeverities;++i){
    hasError|=read->AllowList.pSeverityList[i]==DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR;
    hasCorruption|=read->AllowList.pSeverityList[i]==DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION;
  }
  filterApplied=hasError && hasCorruption;
  Check(filterApplied,"DXGI serious message filter missing");
  Hr(CreateDXGIFactory2(DXGI_CREATE_FACTORY_DEBUG,IID_PPV_ARGS(&factory)),"CreateDXGIFactory2");
  ComPtr<IDXGIAdapter1> adapter;
  Hr(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)),"WARP adapter");
  DXGI_ADAPTER_DESC1 desc{};Hr(adapter->GetDesc1(&desc),"WARP adapter desc");
  Check((desc.Flags&DXGI_ADAPTER_FLAG_SOFTWARE)!=0,"not a software adapter");
  Hr(D3D12CreateDevice(adapter.Get(),D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&device)),"D3D12 WARP device");
  Hr(device.As(&info),"D3D12 info queue");
  D3D12_MESSAGE_SEVERITY serious[]={D3D12_MESSAGE_SEVERITY_CORRUPTION,D3D12_MESSAGE_SEVERITY_ERROR};
  D3D12_INFO_QUEUE_FILTER dfilter{};
  dfilter.AllowList.NumSeverities=2;dfilter.AllowList.pSeverityList=serious;
  Hr(info->AddStorageFilterEntries(&dfilter),"D3D12 serious-only storage filter");
  SIZE_T dbytes=0;Hr(info->GetStorageFilter(nullptr,&dbytes),"D3D12 filter size");
  Check(dbytes>=sizeof(D3D12_INFO_QUEUE_FILTER) && dbytes<=65536,"D3D12 filter unavailable");
  std::vector<BYTE> ddata(dbytes);
  auto* df=reinterpret_cast<D3D12_INFO_QUEUE_FILTER*>(ddata.data());
  Hr(info->GetStorageFilter(df,&dbytes),"D3D12 filter readback");
  bool e=false,c=false;
  for(UINT i=0;i<df->AllowList.NumSeverities;++i){
   e|=df->AllowList.pSeverityList[i]==D3D12_MESSAGE_SEVERITY_ERROR;
   c|=df->AllowList.pSeverityList[i]==D3D12_MESSAGE_SEVERITY_CORRUPTION;
  }
  d3dFilterApplied=e&&c;Check(d3dFilterApplied,"D3D12 serious filter missing");
  if(SUCCEEDED(device.As(&callback)) && callback){
   registered=SUCCEEDED(callback->RegisterMessageCallback(Live,D3D12_MESSAGE_CALLBACK_FLAG_NONE,nullptr,&cookie));
  }
  callbackEver=registered;Check(callbackEver,"live D3D12 serious callback unavailable");
  wc.cbSize=sizeof(wc);wc.lpfnWndProc=DefWindowProcW;wc.hInstance=GetModuleHandleW(nullptr);
  wc.lpszClassName=L"LL20ChurnR6Window";
  Check(RegisterClassExW(&wc)!=0,"register window class");
 }
 void CheckSerious() {
  Check(device->GetDeviceRemovedReason()==S_OK,"device removed");
  const auto dxCount=dxgi->GetNumStoredMessagesAllowedByRetrievalFilters(DXGI_DEBUG_ALL);
  unsigned errors=0;
  for(UINT64 i=0;i<dxCount;++i){
   SIZE_T size=0;Hr(dxgi->GetMessage(DXGI_DEBUG_ALL,i,nullptr,&size),"DXGI message size");
   Check(size>=sizeof(DXGI_INFO_QUEUE_MESSAGE) && size<=65536,"DXGI message bounds");
   std::vector<BYTE> bytes(size);auto* msg=reinterpret_cast<DXGI_INFO_QUEUE_MESSAGE*>(bytes.data());
   Hr(dxgi->GetMessage(DXGI_DEBUG_ALL,i,msg,&size),"DXGI get message");
   if(msg->Severity<=DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR) ++errors;
  }
  const auto dcount=info->GetNumStoredMessagesAllowedByRetrievalFilter();
  for(UINT64 i=0;i<dcount;++i) {
   SIZE_T size=0;Hr(info->GetMessage(i,nullptr,&size),"D3D12 message size");
   Check(size>=sizeof(D3D12_MESSAGE) && size<=65536,"D3D12 message bounds");
   std::vector<BYTE> bytes(size);auto* msg=reinterpret_cast<D3D12_MESSAGE*>(bytes.data());
   Hr(info->GetMessage(i,msg,&size),"D3D12 message");
   if(msg->Severity<=D3D12_MESSAGE_SEVERITY_ERROR) ++errors;
  }
  if(registered){Hr(callback->UnregisterMessageCallback(cookie),"unregister callback");registered=false;}
  const auto discarded=dxgi->GetNumMessagesDiscardedByMessageCountLimit(DXGI_DEBUG_ALL);
  const auto stored=dxgi->GetNumStoredMessages(DXGI_DEBUG_ALL);
  const auto d3dDiscarded=info->GetNumMessagesDiscardedByMessageCountLimit();
  const auto d3dStored=info->GetNumStoredMessages();
  std::cout<<"\"dxgiFilterApplied\":"<<(filterApplied?"true":"false")
    <<",\"dxgiStored\":"<<stored<<",\"dxgiDiscarded\":"<<discarded
    <<",\"dxgiErrors\":"<<errors<<",\"d3d12LiveSerious\":"<<liveSerious.load()
    <<",\"d3d12Callback\":"<<(callbackEver?"true":"false")
    <<",\"d3d12DebugEnabled\":"<<(debugEnabled?"true":"false")
    <<",\"d3d12FilterApplied\":"<<(d3dFilterApplied?"true":"false")
    <<",\"d3d12Stored\":"<<d3dStored<<",\"d3d12Discarded\":"<<d3dDiscarded;
  Check(!errors && !liveSerious.load() && discarded==0 && d3dDiscarded==0,"serious graphics diagnostic or lost message");
 }
 ~Native(){if(registered && callback) callback->UnregisterMessageCallback(cookie);}
};
struct Chain {
 Native& d;Report& log;char id;unsigned gen;unsigned cycle=0,w=320,h=180,frame=0;
 std::uint64_t signal=0,ptr=0;
 HWND window=nullptr;HANDLE event=nullptr;
 ComPtr<ID3D12CommandQueue> queue;
 ComPtr<IDXGISwapChain3> swap;
 ComPtr<ID3D12Fence> fence;
 // R7: actual DIRECT command-list execution, default-heap data, CPU readback.
 // Resources are independently owned per chain and retired after its fence.
 ComPtr<ID3D12Resource> upload, gpu, readback;
 ComPtr<ID3D12CommandAllocator> allocator;
 ComPtr<ID3D12GraphicsCommandList> list;
 bool alive=false;
 Chain(Native& dev,Report& report,char label,unsigned generation):d(dev),log(report),id(label),gen(generation) {
   window=CreateWindowExW(0,L"LL20ChurnR6Window",L"Native WARP churn",
                  WS_OVERLAPPEDWINDOW,20+(id=='B'?350:0),20,400,260,
                  nullptr,nullptr,GetModuleHandleW(nullptr),nullptr);
   Check(window!=nullptr,"native window create");
   ShowWindow(window,SW_SHOWNOACTIVATE);UpdateWindow(window);
   D3D12_COMMAND_QUEUE_DESC q{};q.Type=D3D12_COMMAND_LIST_TYPE_DIRECT;
   Hr(d.device->CreateCommandQueue(&q,IID_PPV_ARGS(&queue)),"DIRECT queue");
   ptr=reinterpret_cast<std::uint64_t>(queue.Get());
   DXGI_SWAP_CHAIN_DESC1 desc{};desc.Width=w;desc.Height=h;desc.BufferCount=2;
   desc.Format=DXGI_FORMAT_R8G8B8A8_UNORM;desc.BufferUsage=DXGI_USAGE_RENDER_TARGET_OUTPUT;
   desc.SampleDesc.Count=1;desc.SwapEffect=DXGI_SWAP_EFFECT_FLIP_DISCARD;
   ComPtr<IDXGISwapChain1> created;
   Hr(d.factory->CreateSwapChainForHwnd(queue.Get(),window,&desc,nullptr,nullptr,&created),"native swapchain");
   Hr(created.As(&swap),"IDXGISwapChain3");
   created.Reset();
   Hr(d.device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)),"fence");
   event=CreateEventW(nullptr,FALSE,FALSE,nullptr);Check(event!=nullptr,"fence event");
   D3D12_RESOURCE_DESC buffer{};
   buffer.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;
   buffer.Width=256;buffer.Height=1;buffer.DepthOrArraySize=1;buffer.MipLevels=1;
   buffer.Format=DXGI_FORMAT_UNKNOWN;buffer.SampleDesc.Count=1;
   buffer.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
   D3D12_HEAP_PROPERTIES hp{};
   hp.Type=D3D12_HEAP_TYPE_UPLOAD;
   Hr(d.device->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&buffer,
       D3D12_RESOURCE_STATE_GENERIC_READ,nullptr,IID_PPV_ARGS(&upload)),"create upload");
   hp.Type=D3D12_HEAP_TYPE_DEFAULT;
   Hr(d.device->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&buffer,
       D3D12_RESOURCE_STATE_COPY_DEST,nullptr,IID_PPV_ARGS(&gpu)),"create default buffer");
   hp.Type=D3D12_HEAP_TYPE_READBACK;
   Hr(d.device->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&buffer,
       D3D12_RESOURCE_STATE_COPY_DEST,nullptr,IID_PPV_ARGS(&readback)),"create readback");
   Hr(d.device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,
       IID_PPV_ARGS(&allocator)),"create command allocator");
   Hr(d.device->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,allocator.Get(),
       nullptr,IID_PPV_ARGS(&list)),"create DIRECT list");
   Hr(list->Close(),"initial command list close");
   alive=true;
   if(id=='A') ++log.opensA;else ++log.opensB;
   log.Log("open",id,gen,ptr,cycle,w,h,signal,fence->GetCompletedValue());
 }
 void Wait() {
   Check(alive,"wait on closed chain");
   const auto next=++signal;
   Hr(queue->Signal(fence.Get(),next),"DIRECT signal");
   if(fence->GetCompletedValue()<next){
     Hr(fence->SetEventOnCompletion(next,event),"SetEventOnCompletion");
     Check(WaitForSingleObject(event,10000)==WAIT_OBJECT_0,"GPU drain timeout");
   }
   const auto done=fence->GetCompletedValue();
   Check(done>=next,"GPU fence not retired");
   ++log.waits;
   log.Log("fence",id,gen,ptr,cycle,w,h,next,done);
 }
 void GpuWork(unsigned current) {
   // Unlike the R6 signal-only fixture, submit real GPU commands.
   // CPU verifies readback bytes from DEFAULT heap after the same queue's fence.
   std::array<std::uint8_t,256> expected{};
   for(unsigned i=0;i<expected.size();++i)
     expected[i]=std::uint8_t((current*17u+gen*31u+(id=='A'?7u:29u)+i*13u)&255u);
   void* mapped=nullptr;
   D3D12_RANGE noRead{0,0};
   Hr(upload->Map(0,&noRead,&mapped),"upload map");
   Check(mapped!=nullptr,"upload map null");
   std::memcpy(mapped,expected.data(),expected.size());
   D3D12_RANGE written{0,expected.size()};
   upload->Unmap(0,&written);
   Hr(allocator->Reset(),"allocator reset");
   Hr(list->Reset(allocator.Get(),nullptr),"list reset");
   list->CopyBufferRegion(gpu.Get(),0,upload.Get(),0,expected.size());
   D3D12_RESOURCE_BARRIER t{};
   t.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
   t.Transition.pResource=gpu.Get();
   t.Transition.Subresource=D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
   t.Transition.StateBefore=D3D12_RESOURCE_STATE_COPY_DEST;
   t.Transition.StateAfter=D3D12_RESOURCE_STATE_COPY_SOURCE;
   list->ResourceBarrier(1,&t);
   list->CopyBufferRegion(readback.Get(),0,gpu.Get(),0,expected.size());
   std::swap(t.Transition.StateBefore,t.Transition.StateAfter);
   list->ResourceBarrier(1,&t);
   Hr(list->Close(),"command list close");
   ID3D12CommandList* commands[]={list.Get()};
   queue->ExecuteCommandLists(1,commands);
   Wait();
   D3D12_RANGE accessed{0,expected.size()};
   void* pixels=nullptr;
   Hr(readback->Map(0,&accessed,&pixels),"readback map");
   Check(pixels!=nullptr,"readback map null");
   const bool match=std::memcmp(pixels,expected.data(),expected.size())==0;
   D3D12_RANGE noWrite{0,0};
   readback->Unmap(0,&noWrite);
   Check(match,"R7 GPU readback mismatch");
   ++log.gpuChecks;
   log.Log("gpu-verified",id,gen,ptr,current,w,h,signal,fence->GetCompletedValue());
 }
 void Frame(unsigned current) {
   Check(alive,"present on closed chain");cycle=current;
   ComPtr<ID3D12Resource> buffer;
   Hr(swap->GetBuffer(swap->GetCurrentBackBufferIndex(),IID_PPV_ARGS(&buffer)),"native GetBuffer");
   buffer.Reset();
   Hr(swap->Present(0,0),"native Present");
   ++frame;
   if(id=='A') ++log.presentsA;else ++log.presentsB;
   log.Log("present",id,gen,ptr,cycle,w,h,signal,fence->GetCompletedValue());
   Wait();
   GpuWork(current);
 }
 void Resize(unsigned current,unsigned width,unsigned height) {
   Check(alive,"resize on closed chain");cycle=current;
   Wait();
   Hr(swap->ResizeBuffers(2,width,height,DXGI_FORMAT_R8G8B8A8_UNORM,0),"native ResizeBuffers");
   w=width;h=height;
   if(id=='A') ++log.resizeA;else ++log.resizeB;
   log.Log("resize",id,gen,ptr,cycle,w,h,signal,fence->GetCompletedValue());
 }
 void Close(unsigned current) {
   if(!alive)return;cycle=current;Wait();
   log.Log("retire",id,gen,ptr,cycle,w,h,signal,fence->GetCompletedValue());
   if(id=='A')++log.retiresA;else ++log.retiresB;
   list.Reset();allocator.Reset();upload.Reset();readback.Reset();gpu.Reset();
   swap.Reset();fence.Reset();queue.Reset();
   CloseHandle(event);event=nullptr;
   Check(DestroyWindow(window)!=0,"DestroyWindow");window=nullptr;alive=false;
 }
 ~Chain() {if(alive){try{Close(cycle);}catch(...){}}}
};
int main(int argc,char** argv){
 try {
  if(argc!=4 || std::string(argv[1])!="--mode") return 2;
  const std::string mode=argv[2],output=argv[3];
  Check(mode=="smoke"||mode=="soak","mode invalid");
  const auto start=Clock::now();
  Report log(output);
  Native d;
  unsigned cycle=0,generation=0;
  auto a=std::make_unique<Chain>(d,log,'A',generation);
  auto b=std::make_unique<Chain>(d,log,'B',0);
  const auto bIdentity=b->ptr;
  do {
    ++cycle;a->Frame(cycle);b->Frame(cycle);
    a->Resize(cycle,320+64*(cycle%3),180+36*(cycle%3));
    if(cycle%3==0)b->Resize(cycle,320+32*(cycle%2),180+18*(cycle%2));
    if(cycle%4==0){
      a->Close(cycle);a.reset();
      Check(b && b->alive && b->ptr==bIdentity,"B changed after A close");
      b->Frame(cycle);++log.bAfterRetire;
      log.Log("b-after-a-retire",'B',0,bIdentity,cycle,b->w,b->h,b->signal,b->fence->GetCompletedValue());
      a=std::make_unique<Chain>(d,log,'A',++generation);
      Check(a->ptr!=bIdentity,"independent DIRECT queue identity collapsed");
      a->Frame(cycle);
    }
    Check(d.device->GetDeviceRemovedReason()==S_OK,"device removed in churn");
  } while (mode=="smoke" ? cycle<12 : std::chrono::duration_cast<std::chrono::seconds>(Clock::now()-start).count()<300);
  a->Close(cycle);b->Close(cycle);a.reset();b.reset();
  const auto ms=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now()-start).count();
  Check(log.opensA==log.retiresA && log.opensB==log.retiresB,"open/retire balance");
  Check(log.bAfterRetire==cycle/4,"B liveness not checked for every A retirement");
  Check(log.gpuChecks==log.presentsA+log.presentsB,"R7 each Present requires GPU readback");
  log.events.flush();Check(log.events.good(),"flush trace");
  std::cout<<"{\"schema\":\"Lemmylevni.LifecycleR7.1\",\"mode\":\""<<mode
   <<"\",\"cycles\":"<<cycle<<",\"durationMs\":"<<ms
   <<",\"opensA\":"<<log.opensA<<",\"retiresA\":"<<log.retiresA
   <<",\"opensB\":"<<log.opensB<<",\"retiresB\":"<<log.retiresB
   <<",\"presentsA\":"<<log.presentsA<<",\"presentsB\":"<<log.presentsB
   <<",\"resizeA\":"<<log.resizeA<<",\"resizeB\":"<<log.resizeB
   <<",\"waits\":"<<log.waits<<",\"afterA\":"<<log.bAfterRetire<<",\"gpuChecks\":"<<log.gpuChecks
   <<",\"events\":"<<log.seq<<",";
  d.CheckSerious();
  std::cout<<",\"realWindows\":true,\"warp\":true,\"privateHost\":false,\"actualGame\":false,\"physicalGpu\":false,\"pass\":true}\n";
  return 0;
 }catch(const std::exception& ex){std::fprintf(stderr,"LIFECYCLE_FAIL %s\n",ex.what());return 17;}
}
