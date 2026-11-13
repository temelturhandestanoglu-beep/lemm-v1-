// Lemmylevni 1.4.0 — isolated Windows NR replay; no game hooks or FG.
#include "../OptiScaler/dlssnr/capture/NrCaptureIO.h"
#include "../OptiScaler/dlssnr/capture/NrCaptureRead.h"
#include "../external/nlohmann/json.hpp"
#include <d3d12.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <iostream>
#include <chrono>
#include <algorithm>
#include <cwchar>
using namespace Lemmylevni::NrCapture;
using nlohmann::json;
template<class T> using Ptr=Microsoft::WRL::ComPtr<T>;
struct Frame {DiskHeader header{};LmxxfNrFrameInfo fi{};MochizukiNrControls controls{};MochizukiNrInfo info{};std::array<std::vector<char>,4> data;std::string hash;};
static void Hr(HRESULT hr,const char* why){Require(SUCCEEDED(hr),why);}
static void Rc(int value,const char* why){Require(value==LMXXF_NR_OK,why);}
static json ReadJson(const std::filesystem::path& p){Require(std::filesystem::is_regular_file(p)&&!std::filesystem::is_symlink(p)&&std::filesystem::file_size(p)<65536,"Bildirim eksik veya çok büyük");std::ifstream s(p);return json::parse(s);}
static std::array<Frame,MaxFrames> Load(const std::filesystem::path& root){
 auto m=ReadJson(root/"manifest.json");Require(m.value("schema",0)==1&&m.value("complete",false)&&m.value("frames",0)==MaxFrames&&m.value("history_reset_first",false),"Tamamlanmış sekiz karelik kayıt gereklidir");
 Require(m.contains("files")&&m["files"].is_array()&&m["files"].size()==MaxFrames,"Kayıt dosya listesi geçersiz");
 std::array<Frame,MaxFrames> frames;Budget budget;Evidence evidence;std::string auxiliary;
 for(unsigned i=0;i<MaxFrames;++i){auto& f=frames[i];auto name=FrameName(i);auto p=root/name;const auto& row=m["files"][i];
  Require(row.at("name")==name&&std::filesystem::is_regular_file(p)&&!std::filesystem::is_symlink(p),"Kare adı veya dosyası geçersiz");
  auto bytes=std::filesystem::file_size(p);Require(bytes>=sizeof(DiskHeader)+sizeof(f.fi)+sizeof(f.controls)+PreviousInfoBytes&&bytes<=MaxBytes&&row.at("bytes")==bytes,"Kare boyutu geçersiz");
  f.hash=Sha256File(p);Require(row.at("sha256")==f.hash,"Kare SHA-256 eşleşmiyor");std::ifstream in(p,std::ios::binary);
  in.read(reinterpret_cast<char*>(&f.header),sizeof(f.header));Require(bool(in)&&ValidHeader(f.header,i)&&FrameBytes(f.header)==bytes,"Kare başlığı/ABI/biçimi geçersiz");
  in.read(reinterpret_cast<char*>(&f.fi),sizeof(f.fi));in.read(reinterpret_cast<char*>(&f.controls),sizeof(f.controls));Require(ReadInfoBlock(in,f.header.infoBytes,f.info),"Kayıt bilgi bloğu geçersiz");
  Require(bool(in)&&CleanParameters(f.fi)&&f.controls.struct_size==sizeof(f.controls)&&f.controls.flags==0&&f.info.struct_size==f.header.infoBytes&&(!i?f.fi.reset!=0:true),"Kayıt ayarları veya ilk geçmiş sıfırlaması geçersiz");
  Require(!f.info.building&&!f.info.failed&&evidence.Observe(f.fi.frame_id,f.info.fast_frame_id,f.info.fast_real_passes>0,(f.info.model_identity_flags&MOCHIZUKI_NR_MODEL_BASE_PINNED)!=0,f.info.model_sha256,f.info.model_generation),"Kaydın gerçek model kimliği doğrulanamadı");
  Require(f.fi.color_width<=f.header.texture[0].width&&f.fi.color_height<=f.header.texture[0].height,"Geçerli renk alanı doku sınırını aşıyor");
  if(f.fi.flags&LMXXF_NR_FRAME_FLAG_TEMPORAL)Require(f.header.texture[1].bytes!=0,"Geçmiş için gerekli hareket girdisi eksik");
  std::string currentAux;
  if(f.info.auxiliary_bytes){Require((f.info.model_identity_flags&MOCHIZUKI_NR_MODEL_AUX_PINNED)&&Hash(f.info.auxiliary_sha256),"Ek model kimliği yok");currentAux=f.info.auxiliary_sha256;}
  if(!i)auxiliary=currentAux;else Require(auxiliary==currentAux&&f.header.createFlags==frames[0].header.createFlags&&f.header.vendor==frames[0].header.vendor&&f.header.device==frames[0].header.device,"Kayıt sırasında model/cihaz/çalışma modu değişmiş");
  std::uint64_t expected=sizeof(DiskHeader)+sizeof(f.fi)+sizeof(f.controls)+f.header.infoBytes;
  for(unsigned j=0;j<4;++j){auto n=f.header.texture[j].bytes;if(!n)continue;Require(budget.Take(n),"512 MiB kayıt sınırı aşıldı");expected+=n;f.data[j].resize(size_t(n));in.read(f.data[j].data(),std::streamsize(n));Require(bool(in),"Kare verisi yarım kalmış");}
  Require(expected==bytes&&FrameBytes(f.header)==bytes&&in.peek()==std::char_traits<char>::eof(),"Kare uzunluğu eşleşmiyor");
 }
 return frames;
}
static void Barrier(ID3D12GraphicsCommandList* list,ID3D12Resource* resource,D3D12_RESOURCE_STATES from,D3D12_RESOURCE_STATES to){if(from==to)return;D3D12_RESOURCE_BARRIER b{};b.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;b.Transition={resource,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,from,to};list->ResourceBarrier(1,&b);}
struct Storage {Ptr<ID3D12Resource> texture,upload,readback;D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp{};UINT64 bytes=0;};
struct Replay {
 bool interleavedComparison=false;
 Ptr<ID3D12Device> device;Ptr<ID3D12CommandQueue> queue;Ptr<ID3D12Fence> fence;UINT64 signal=0;HANDLE event=nullptr;
 Ptr<ID3D12CommandAllocator> pa,ca;Ptr<ID3D12GraphicsCommandList> producer,consumer;
 std::array<std::array<Storage,4>,MaxFrames> storage;
 LmxxfNrApi api{};void* session=nullptr;HMODULE module=nullptr;PFN_MochizukiNrSetControls controls=nullptr;PFN_MochizukiNrGetInfo info=nullptr;PFN_MochizukiNrSetExposure exposure=nullptr;
 void Setup(const Frame& f,const std::filesystem::path& runtime,const std::filesystem::path& assets){
  Ptr<IDXGIFactory4> factory;Hr(CreateDXGIFactory1(IID_PPV_ARGS(&factory)),"DXGI oluşturulamadı");Ptr<IDXGIAdapter1> selected;
  for(UINT i=0;;++i){Ptr<IDXGIAdapter1> a;if(factory->EnumAdapters1(i,&a)==DXGI_ERROR_NOT_FOUND)break;DXGI_ADAPTER_DESC1 d{};Hr(a->GetDesc1(&d),"GPU kimliği okunamadı");if(d.VendorId==f.header.vendor&&d.DeviceId==f.header.device&&!(d.Flags&DXGI_ADAPTER_FLAG_SOFTWARE)){selected=a;break;}}
  Require(selected!=nullptr,"Kaydı alan GPU modeli bu sistemde bulunamadı");Hr(D3D12CreateDevice(selected.Get(),D3D_FEATURE_LEVEL_12_0,IID_PPV_ARGS(&device)),"D3D12 cihazı açılamadı");
  D3D12_COMMAND_QUEUE_DESC q{};q.Type=D3D12_COMMAND_LIST_TYPE_DIRECT;Hr(device->CreateCommandQueue(&q,IID_PPV_ARGS(&queue)),"GPU kuyruğu açılamadı");
  Hr(device->CreateCommandAllocator(q.Type,IID_PPV_ARGS(&pa)),"Girdi komut belleği açılamadı");Hr(device->CreateCommandAllocator(q.Type,IID_PPV_ARGS(&ca)),"Çıktı komut belleği açılamadı");
  Hr(device->CreateCommandList(0,q.Type,pa.Get(),nullptr,IID_PPV_ARGS(&producer)),"Girdi listesi açılamadı");Hr(producer->Close(),"Girdi listesi kapatılamadı");
  Hr(device->CreateCommandList(0,q.Type,ca.Get(),nullptr,IID_PPV_ARGS(&consumer)),"Çıktı listesi açılamadı");Hr(consumer->Close(),"Çıktı listesi kapatılamadı");
  Hr(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)),"GPU fence oluşturulamadı");event=CreateEventW(nullptr,FALSE,FALSE,nullptr);Require(event!=nullptr,"GPU bekleme olayı açılamadı");
  module=LoadLibraryExW(runtime.c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);Require(module!=nullptr,"Mochizuki çalışma zamanı veya bağımlılığı yüklenemedi");
  auto get=reinterpret_cast<int32_t(*)(uint32_t,LmxxfNrApi*)>(GetProcAddress(module,"LmxxfNrGetApi"));Require(get!=nullptr,"NR ABI bulunamadı");api.struct_size=sizeof(api);Rc(get(LMXXF_NR_ABI_VERSION,&api),"NR ABI uyumsuz");
  Require(api.Create&&api.PrepareSession&&api.PrepareFrame&&api.RecordInputs&&api.RecordOutputs&&api.EnqueueHip&&api.Retire&&api.CancelUnsubmitted&&api.Drain&&api.Destroy,"NR API eksik");
  controls=reinterpret_cast<PFN_MochizukiNrSetControls>(GetProcAddress(module,"MochizukiNrSetControls"));info=reinterpret_cast<PFN_MochizukiNrGetInfo>(GetProcAddress(module,"MochizukiNrGetInfo"));exposure=reinterpret_cast<PFN_MochizukiNrSetExposure>(GetProcAddress(module,"MochizukiNrSetExposure"));Require(controls&&info&&exposure,"Mochizuki ayar/kimlik API eksik");
  auto getFeatures=reinterpret_cast<PFN_MochizukiNrGetFeatures>(GetProcAddress(module,"MochizukiNrGetFeatures"));
  Require(getFeatures && (getFeatures() & MOCHIZUKI_NR_FEATURE_OBSERVED_WORK),"Çalışma zamanı gerçek iş kanıtını desteklemiyor");
  auto dir=assets.wstring();LmxxfNrCreateInfo ci{};ci.struct_size=sizeof(ci);ci.device=device.Get();ci.queue=queue.Get();ci.assets_directory=dir.c_str();ci.flags=f.header.createFlags;Rc(api.Create(&ci,&session),"NR oturumu oluşturulamadı");Require(session!=nullptr,"NR oturumu boş");Rc(api.PrepareSession(session),"NR modeli hazırlanamıyor; varlıkları ve GPU sürücüsünü kontrol edin");
 }
 void Buffer(Ptr<ID3D12Resource>& resource,UINT64 bytes,D3D12_HEAP_TYPE type,D3D12_RESOURCE_STATES state){D3D12_HEAP_PROPERTIES heap{};heap.Type=type;D3D12_RESOURCE_DESC d{};d.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;d.Width=bytes;d.Height=1;d.DepthOrArraySize=d.MipLevels=1;d.SampleDesc.Count=1;d.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;Hr(device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&d,state,nullptr,IID_PPV_ARGS(&resource)),"GPU aktarım belleği ayrılamadı");}
 void Upload(Storage& s,const TextureHeader& h,const std::vector<char>& bytes){
  if(!h.bytes)return;D3D12_RESOURCE_DESC d{};d.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;d.Width=h.width;d.Height=h.height;d.DepthOrArraySize=d.MipLevels=1;d.Format=DXGI_FORMAT(h.format);d.SampleDesc.Count=1;
  D3D12_HEAP_PROPERTIES heap{};heap.Type=D3D12_HEAP_TYPE_DEFAULT;Hr(device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&d,D3D12_RESOURCE_STATE_COPY_DEST,nullptr,IID_PPV_ARGS(&s.texture)),"Girdi dokusu ayrılamadı");
  device->GetCopyableFootprints(&d,0,1,0,&s.fp,nullptr,nullptr,&s.bytes);Buffer(s.upload,s.bytes,D3D12_HEAP_TYPE_UPLOAD,D3D12_RESOURCE_STATE_GENERIC_READ);
  void* p=nullptr;D3D12_RANGE empty{0,0};Hr(s.upload->Map(0,&empty,&p),"Girdi aktarımı eşlenemedi");for(unsigned y=0;y<h.height;++y)std::memcpy(static_cast<char*>(p)+s.fp.Offset+size_t(y)*s.fp.Footprint.RowPitch,bytes.data()+size_t(y)*h.rowBytes,h.rowBytes);s.upload->Unmap(0,nullptr);
  D3D12_TEXTURE_COPY_LOCATION a{},b{};a.pResource=s.upload.Get();a.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;a.PlacedFootprint=s.fp;b.pResource=s.texture.Get();b.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;producer->CopyTextureRegion(&b,0,0,0,&a,nullptr);Barrier(producer.Get(),s.texture.Get(),D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_STATE_COMMON);
 }
 MochizukiNrInfo Info(){MochizukiNrInfo result{};result.struct_size=sizeof(result);Rc(info(session,&result),"Model kimliği okunamadı");Require(ValidReplayInfo(result),"Çalışma zamanı model kanıtı ABI'si desteklenmiyor");return result;}
 void Identity(const Frame& f,const MochizukiNrInfo& now){Require(!now.building&&!now.failed&&(now.model_identity_flags&MOCHIZUKI_NR_MODEL_BASE_PINNED)&&Hash(now.model_sha256)&&std::strcmp(f.info.model_sha256,now.model_sha256)==0&&f.info.active_model==now.active_model&&f.info.model_w==now.model_w&&f.info.model_h==now.model_h&&f.info.max_passes==now.max_passes&&f.info.renodx_effective==now.renodx_effective&&f.info.model_bytes==now.model_bytes&&f.info.auxiliary_bytes==now.auxiliary_bytes,"Tekrar aynı modeli kullanmıyor; sonuç reddedildi");if(now.auxiliary_bytes)Require((now.model_identity_flags&MOCHIZUKI_NR_MODEL_AUX_PINNED)&&Hash(now.auxiliary_sha256)&&std::strcmp(f.info.auxiliary_sha256,now.auxiliary_sha256)==0,"Ek model farklı");}
 json Run(Frame& f,unsigned index,const std::filesystem::path& folder){
  Hr(pa->Reset(),"Girdi belleği sıfırlanamadı");Hr(ca->Reset(),"Çıktı belleği sıfırlanamadı");Hr(producer->Reset(pa.Get(),nullptr),"Girdi listesi sıfırlanamadı");Hr(consumer->Reset(ca.Get(),nullptr),"Çıktı listesi sıfırlanamadı");
  auto& mem=storage[index];for(unsigned j=0;j<3;++j)Upload(mem[j],f.header.texture[j],f.data[j]);
  auto fi=f.fi;fi.command_list=producer.Get();fi.color=mem[0].texture.Get();fi.motion=mem[1].texture.Get();fi.depth=mem[2].texture.Get();fi.color_state=fi.motion_state=fi.depth_state=D3D12_RESOURCE_STATE_COMMON;
  Rc(controls(session,&f.controls),"Kaydedilen ayarlar uygulanamadı");Rc(exposure(session,f.header.exposure),"Kaydedilen pozlama uygulanamadı");
  LmxxfNrJob job{};const auto until=GetTickCount64()+180000;
  for(;;){job={};job.struct_size=sizeof(job);const auto rc=api.PrepareFrame(session,&fi,&job);auto state=Info();
   if(rc==LMXXF_NR_OK&&job.handle&&job.private_output&&!state.building&&!state.failed){Identity(f,state);break;}
   if(job.handle)Rc(api.CancelUnsubmitted(session,job.handle),"Hazır olmayan iş iptal edilemedi");
   Require((rc==LMXXF_NR_UNAVAILABLE||rc==LMXXF_NR_OK)&&!state.failed&&GetTickCount64()<until,"Model hazırlığı başarısız veya 180 saniyeyi aştı");Sleep(25);
  }
  Rc(api.RecordInputs(session,job.handle,producer.Get()),"NR girdileri kaydedilemedi");Rc(api.RecordOutputs(session,job.handle,consumer.Get()),"NR çıktıları kaydedilemedi");
  auto output=static_cast<ID3D12Resource*>(job.private_output);auto d=output->GetDesc();const auto& h=f.header.texture[3];Require(d.Width==h.width&&d.Height==h.height&&unsigned(d.Format)==h.format&&d.MipLevels==1&&d.SampleDesc.Count==1,"Model çıktı biçimi kayıtla eşleşmiyor");
  auto& out=mem[3];out.texture=output;device->GetCopyableFootprints(&d,0,1,0,&out.fp,nullptr,nullptr,&out.bytes);Buffer(out.readback,out.bytes,D3D12_HEAP_TYPE_READBACK,D3D12_RESOURCE_STATE_COPY_DEST);
  Barrier(consumer.Get(),output,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COPY_SOURCE);D3D12_TEXTURE_COPY_LOCATION from{},to{};from.pResource=output;from.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;to.pResource=out.readback.Get();to.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;to.PlacedFootprint=out.fp;consumer->CopyTextureRegion(&to,0,0,0,&from,nullptr);Barrier(consumer.Get(),output,D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
  Hr(producer->Close(),"Girdi komutları kapatılamadı");Hr(consumer->Close(),"Çıktı komutları kapatılamadı");auto start=std::chrono::steady_clock::now();ID3D12CommandList* p=producer.Get();queue->ExecuteCommandLists(1,&p);int accepted=api.EnqueueHip(session,job.handle,queue.Get());p=consumer.Get();queue->ExecuteCommandLists(1,&p);
  Hr(queue->Signal(fence.Get(),++signal),"GPU Signal başarısız");Hr(fence->SetEventOnCompletion(signal,event),"GPU tamamlanma olayı kurulamadı");Require(WaitForSingleObject(event,30000)==WAIT_OBJECT_0&&Completed(fence->GetCompletedValue(),signal),"GPU işi tamamlanmadı; kaynaklar yeniden kullanılmadı");
  auto ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();auto actual=Info();Identity(f,actual);Require(accepted==LMXXF_NR_OK&&actual.fast_frame_id==fi.frame_id&&ReplayPassesMatch(f.info.fast_real_passes,actual.fast_real_passes,interleavedComparison),"Gerçek NR geçişi eşleşmedi; çıktı kabul edilmedi");Rc(api.Retire(session,job.handle),"NR işi emekli edilemedi");
  auto file=folder/("cikti-"+std::to_string(index)+".bin");std::ofstream stream(file,std::ios::binary);Require(bool(stream),"Çıktı dosyası açılamadı");void* pixels=nullptr;D3D12_RANGE read{0,SIZE_T(out.bytes)};Hr(out.readback->Map(0,&read,&pixels),"Tamamlanmış çıktı okunamadı");for(unsigned y=0;y<h.height;++y)stream.write(static_cast<char*>(pixels)+out.fp.Offset+size_t(y)*out.fp.Footprint.RowPitch,h.rowBytes);D3D12_RANGE empty{0,0};out.readback->Unmap(0,&empty);stream.close();Require(bool(stream),"Çıktı dosyası tamamlanamadı");
  json result={{"index",index},{"input_sha256",f.hash},{"output_sha256",Sha256File(file)},{"cpu_wall_ms",ms},{"texture",{{"width",h.width},{"height",h.height},{"format",h.format},{"bytes",h.bytes}}},{"model_sha256",actual.model_sha256},{"real_passes",actual.fast_real_passes},{"fast_requested_settings",ReplayFastSettings(f.info,actual)}};
  // The private consumer fence completed; these per-frame resources can now be released.
  for(auto& x:mem)x={};return result;
 }
};
int wmain(int argc,wchar_t** argv){SetConsoleOutputCP(CP_UTF8);try{
 Require(argc==5||(argc==6&&std::wcscmp(argv[5],L"--interleaved-ab")==0),"Kullanım: NR-TEKRAR.exe çalışma-zamanı.dll varlık-klasörü kayıt-klasörü yeni-çıktı-klasörü [--interleaved-ab]");
 auto runtime=std::filesystem::absolute(argv[1]),assets=std::filesystem::absolute(argv[2]),capture=std::filesystem::absolute(argv[3]),output=std::filesystem::absolute(argv[4]);
 Require(std::filesystem::is_regular_file(runtime)&&std::filesystem::is_directory(assets)&&!std::filesystem::exists(output),"Çalışma zamanı/varlık yolu geçersiz veya çıktı klasörü zaten var");
 std::cout<<"Oturum ayarları kayıttan geri yüklenir. Fast Passes çalışma zamanının güncel dlssnr-amd.ini ayarlarını kullanır. Aynı geçiş sayısı, aynı Fast işleme kanıtı değildir.\n";
 auto frames=Load(capture);const auto captureHash=Sha256File(capture/"manifest.json"),runtimeHash=Sha256File(runtime);Require(std::filesystem::create_directories(output),"Çıktı klasörü açılamadı");
 // Process-owned on failure: never destruct a queue/resource with uncertain completion.
 auto* replay=new Replay();replay->interleavedComparison=argc==6;replay->Setup(frames[0],runtime,assets);json result={{"schema",1},{"product_version","1.4.0"},{"interleaved_comparison",replay->interleavedComparison},{"gpu_executed",false},{"capture_sha256",captureHash},{"runtime_sha256",runtimeHash},{"timing_scope","CPU gönderim ve GPU tamamlanmasını bekleme; saf GPU süresi veya oyun FPS değildir"},{"frames",json::array()}};
 for(unsigned i=0;i<MaxFrames;++i){std::cout<<"NR karesi çalıştırılıyor: "<<i+1<<" / 8\n";result["frames"].push_back(replay->Run(frames[i],i,output));}
 Rc(replay->api.Drain(replay->session),"NR oturumu boşaltılamadı");Rc(replay->api.Destroy(replay->session),"NR oturumu kapatılamadı");replay->session=nullptr;
 Require(Sha256File(runtime)==runtimeHash&&Sha256File(capture/"manifest.json")==captureHash,"Kaynak dosyaları işlem sırasında değişti");result["gpu_executed"]=true;
 std::ofstream report(output/"sonuc.json.tmp");report<<result.dump(2);report.close();Require(bool(report),"Sonuç raporu yazılamadı");std::filesystem::rename(output/"sonuc.json.tmp",output/"sonuc.json");std::cout<<"Sekiz gerçek NR tekrarı tamamlandı. Oyun veya XeMFG testi değildir.\n";return 0;
 }catch(const std::exception& e){std::cerr<<"İşlem tamamlanamadı: "<<e.what()<<"\n";ExitProcess(1);}}
