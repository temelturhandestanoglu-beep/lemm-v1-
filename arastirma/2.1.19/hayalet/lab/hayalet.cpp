// Deney programi. Gercek nr::renodx::Stage + GERCEK Mochizuki NR agi (nr::Runtime, RDNA2 golgelendiricileri). Urun koduna girmez.
#include <vulkan/vulkan.h>
static VkResult cihaz(VkPhysicalDevice p,const VkDeviceCreateInfo*di,const VkAllocationCallbacks*a,VkDevice*d){
  VkPhysicalDeviceWorkgroupMemoryExplicitLayoutFeaturesKHR w{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_WORKGROUP_MEMORY_EXPLICIT_LAYOUT_FEATURES_KHR};
  VkPhysicalDeviceVulkan11Features v1{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_1_FEATURES,&w};
  VkPhysicalDeviceVulkan12Features v2{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES,&v1};
  VkPhysicalDeviceVulkan13Features v3{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES,&v2};
  VkPhysicalDeviceFeatures2 f{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2,&v3};vkGetPhysicalDeviceFeatures2(p,&f);
  VkDeviceCreateInfo n=*di;n.pNext=&f;n.pEnabledFeatures=nullptr;const char*e[]={VK_KHR_WORKGROUP_MEMORY_EXPLICIT_LAYOUT_EXTENSION_NAME};n.enabledExtensionCount=1;n.ppEnabledExtensionNames=e;return vkCreateDevice(p,&n,a,d);}
#define vkCreateDevice cihaz
#define main reno216_main
#include "reno_gpu216_vk.cpp"
#undef main
#include "nr_runtime.hpp"
#include <array>
#include <cstring>
#include <sstream>
#include <cstdio>
#include <cmath>
#include <fstream>
#include <chrono>
#ifdef HALF
static unsigned clockIndex;
extern "C" std::chrono::steady_clock::time_point __wrap__ZNSt6chrono3_V212steady_clock3nowEv() noexcept { return std::chrono::steady_clock::time_point(std::chrono::nanoseconds(1000000000LL+(1000000000LL*clockIndex)/60)); }
constexpr VkFormat CF=VK_FORMAT_R16G16B16A16_SFLOAT;
#else
constexpr VkFormat CF=VK_FORMAT_R8G8B8A8_UNORM;
#endif
#ifndef W_
#define W_ 256
#define H_ 144
#endif
extern "C" int nr_oz_yer(int,VkBuffer*,size_t*,size_t*);
namespace {
constexpr unsigned W=W_,H=H_;
struct Img{VkImage i{};VkDeviceMemory m{};};
struct Net{
  Gpu&gpu;VkDescriptorPool pool{};unsigned frame=0;std::unique_ptr<nr::Runtime> rt;float mx=1.f/W,my=1.f/H;unsigned adim=0,gecmis=0;
  Net(Gpu&g,const char*kok):gpu(g){
    nr::RuntimeConfig c;c.root=kok;c.width=W;c.height=H;c.colour_format=VK_FORMAT_R16G16B16A16_SFLOAT;c.native_compose=true;c.motion_point=true;c.network=std::getenv("KUCUK")?1:0;c.arch=nr::Arch::rdna2;c.max_passes=1;
    nr::TemporalConfig t;t.enable=true;nr::HostDevice h=gpu;h.arch=nr::Arch::rdna2;h.buffer_device_address=true;
    rt=std::make_unique<nr::Runtime>(h,c,nr::ControlMaskConfig{},t);std::printf("ag %ux%u adim %u\n",rt->model_width(),rt->model_height(),rt->network_steps());
    VkDescriptorPoolSize s{VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,1};VkDescriptorPoolCreateInfo dp{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};dp.poolSizeCount=1;dp.pPoolSizes=&s;dp.maxSets=1;VK_OK(vkCreateDescriptorPool(gpu.device,&dp,nullptr,&pool));}
  // MochizukiNrRuntime.cpp RecordReno'daki ag cagrisinin aynisi
  void record(unsigned pass,const nr::ColourFrame&p,const nr::ColourFrame&n,const Stage::NetworkMotion&nm,const nr::ColourFrame&mv,bool reset){
    nr::EngineFrame e{};e.colour=p;e.target=n;e.motion=mv;e.motion_scale_x=mx;e.motion_scale_y=my;e.motion_texture_width=mv.width;e.motion_texture_height=mv.height;e.reset=reset;e.feature=pass+1;
    if(nm.use){e.motion=nm.motion;e.motion_scale_x=e.motion_scale_y=1.f;e.motion_texture_width=nm.motion.width;e.motion_texture_height=nm.motion.height;}
    if(nm.history.image)e.history=nm.history;
    nr::Controls c{};if(const char*q=std::getenv("OTOMASKE"))c.automatic_mask=q[0]!='0';if(nm.raw){c.intensity=1.f;rt->set_style_grade(false);}else rt->set_style_grade(true);
    if(bir)dok_kopya(0,p.image);auto r=rt->record_engine(gpu.cmd,e,c);adim+=r.frame.network_dispatches;gecmis+=r.history_consumed;dok_kopya(bir?1:pass,n.image);
#ifdef OZ
    oz_kopya(bir?0:pass);
#endif
  }
  VkBuffer db[4]{};VkDeviceMemory dm_[4]{};_Float16*dp_[4]{};bool dok=std::getenv("GECIS_YAZ")!=nullptr,bir=false;
  void dok_kur(){if(!dok)return;for(int i=0;i<4;++i){VkBufferCreateInfo b{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};b.size=size_t(W)*H*8;b.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT;VK_OK(vkCreateBuffer(gpu.device,&b,nullptr,&db[i]));VkMemoryRequirements r{};vkGetBufferMemoryRequirements(gpu.device,db[i],&r);gpu.allocate(r,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,dm_[i]);VK_OK(vkBindBufferMemory(gpu.device,db[i],dm_[i],0));VK_OK(vkMapMemory(gpu.device,dm_[i],0,VK_WHOLE_SIZE,0,(void**)&dp_[i]));}}
  void dok_kopya(unsigned pass,VkImage im){if(!dok||pass>=4)return;VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER};b.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT;b.dstAccessMask=VK_ACCESS_TRANSFER_READ_BIT;vkCmdPipelineBarrier(gpu.cmd,all,transfer,0,1,&b,0,nullptr,0,nullptr);VkBufferImageCopy c{};c.imageSubresource=layer;c.imageExtent={W,H,1};vkCmdCopyImageToBuffer(gpu.cmd,im,VK_IMAGE_LAYOUT_GENERAL,db[pass],1,&c);}
  void dok_yaz(std::ofstream&o,unsigned n){if(!dok)return;std::vector<uint16_t> v(size_t(W)*H*3);for(unsigned p=0;p<n;++p){for(size_t i=0;i<size_t(W)*H;++i)for(int k=0;k<3;++k){float x=float(dp_[p][i*4+k]);v[i*3+k]=uint16_t(std::lround(65535.f*std::min(std::max(x,0.f),1.f)));}o.write((char*)v.data(),v.size()*2);}}
#ifdef OZ
  // OZ_YAZ=552,520,... : her ag cagrisindan sonra bu katman ciktilarini (blok*8) oldugu gibi al
  std::vector<int> ozk;VkBuffer ozb[4]{};VkDeviceMemory ozm[4]{};char*ozp[4]{};std::vector<size_t> ozn;size_t ozt=0;
  void oz_kur(){if(const char*e=std::getenv("OZ_YAZ")){std::stringstream q(e);std::string x;while(std::getline(q,x,','))ozk.push_back(std::atoi(x.c_str()));}}
  void oz_kopya(unsigned pass){if(ozk.empty()||pass>=4)return;VkBuffer a{};size_t o=0,n=0;
    if(!ozt){for(int k:ozk){if(!nr_oz_yer(k,&a,&o,&n)){std::fprintf(stderr,"ozellik yok %d\n",k);std::exit(3);}ozn.push_back(n);ozt+=n;std::printf("ozellik %d bayt %zu\n",k,n);}
      for(int i=0;i<4;++i){VkBufferCreateInfo b{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};b.size=ozt;b.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT;VK_OK(vkCreateBuffer(gpu.device,&b,nullptr,&ozb[i]));VkMemoryRequirements r{};vkGetBufferMemoryRequirements(gpu.device,ozb[i],&r);gpu.allocate(r,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,ozm[i]);VK_OK(vkBindBufferMemory(gpu.device,ozb[i],ozm[i],0));VK_OK(vkMapMemory(gpu.device,ozm[i],0,VK_WHOLE_SIZE,0,(void**)&ozp[i]));}}
    VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER};b.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT;b.dstAccessMask=VK_ACCESS_TRANSFER_READ_BIT;vkCmdPipelineBarrier(gpu.cmd,all,transfer,0,1,&b,0,nullptr,0,nullptr);
    size_t at=0;for(int k:ozk){nr_oz_yer(k,&a,&o,&n);VkBufferCopy c{o,at,n};vkCmdCopyBuffer(gpu.cmd,a,ozb[pass],1,&c);at+=n;}
    b.srcAccessMask=VK_ACCESS_TRANSFER_READ_BIT;b.dstAccessMask=VK_ACCESS_MEMORY_WRITE_BIT;vkCmdPipelineBarrier(gpu.cmd,transfer,all,0,1,&b,0,nullptr,0,nullptr);}
  void oz_yaz(std::ofstream&o,unsigned n){if(ozt)for(unsigned p=0;p<n;++p)o.write(ozp[p],ozt);}
#endif
  void clear(){}
};
nr::ColourFrame upload(Frame&f){
  auto cmd=f.gpu.cmd;VkBufferImageCopy c{};c.bufferRowLength=f.pitch/f.texel;c.bufferImageHeight=H;c.imageExtent={W,H,1};c.imageSubresource=layer;
  transition(cmd,f.image,VK_IMAGE_LAYOUT_UNDEFINED,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,all,0,transfer,VK_ACCESS_TRANSFER_WRITE_BIT);
  vkCmdCopyBufferToImage(cmd,f.staging,f.image,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,1,&c);
  transition(cmd,f.image,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,VK_IMAGE_LAYOUT_GENERAL,transfer,VK_ACCESS_TRANSFER_WRITE_BIT,all,rw);
  nr::ColourFrame o{};o.image=f.image;o.format=f.format;o.width=W;o.height=H;o.usage=bridgeUsage;return o;}
}
// kalite KOK SPV FRAMES SAHNE KARE CIKTI GRUP... ; GRUP = O2,S2,O3,S3 : ilki gercek agi calistirir, otekiler ayni cevabi alir. Ag girdileri bayt bayt karsilastirilir.
struct Sec{char y;float g;std::string ad;};
struct Depo{Gpu&g;VkImage im[2]{};VkDeviceMemory m[2]{};bool yeni=true;
  Depo(Gpu&x):g(x){for(int i=0;i<2;++i){VkImageCreateInfo ii{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};ii.imageType=VK_IMAGE_TYPE_2D;ii.format=VK_FORMAT_R16G16B16A16_SFLOAT;ii.extent={W,H,1};ii.mipLevels=ii.arrayLayers=1;ii.samples=VK_SAMPLE_COUNT_1_BIT;ii.tiling=VK_IMAGE_TILING_OPTIMAL;ii.usage=VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT;VK_OK(vkCreateImage(g.device,&ii,nullptr,&im[i]));VkMemoryRequirements r{};vkGetImageMemoryRequirements(g.device,im[i],&r);g.allocate(r,VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT,m[i]);VK_OK(vkBindImageMemory(g.device,im[i],m[i],0));}}
  void es(VkCommandBuffer c){VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER};b.srcAccessMask=b.dstAccessMask=rw;vkCmdPipelineBarrier(c,all,all,0,1,&b,0,nullptr,0,nullptr);}
  void ilk(VkCommandBuffer c){if(!yeni)return;yeni=false;for(auto i:im)transition(c,i,VK_IMAGE_LAYOUT_UNDEFINED,VK_IMAGE_LAYOUT_GENERAL,all,0,all,rw);}
  void kop(VkCommandBuffer c,VkImage a,VkImage b){es(c);VkImageCopy k{};k.srcSubresource=k.dstSubresource=layer;k.extent={W,H,1};vkCmdCopyImage(c,a,VK_IMAGE_LAYOUT_GENERAL,b,VK_IMAGE_LAYOUT_GENERAL,1,&k);es(c);}};
struct Gir{Gpu&g;VkBuffer b{};VkDeviceMemory m{};char*p{};static constexpr size_t N=size_t(W)*H*8;
  Gir(Gpu&x):g(x){VkBufferCreateInfo c{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};c.size=N*2;c.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT;VK_OK(vkCreateBuffer(g.device,&c,nullptr,&b));VkMemoryRequirements r{};vkGetBufferMemoryRequirements(g.device,b,&r);g.allocate(r,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,m);VK_OK(vkBindBufferMemory(g.device,b,m,0));VK_OK(vkMapMemory(g.device,m,0,VK_WHOLE_SIZE,0,(void**)&p));}
  void al(VkCommandBuffer c,VkImage i,unsigned k){VkMemoryBarrier q{VK_STRUCTURE_TYPE_MEMORY_BARRIER};q.srcAccessMask=q.dstAccessMask=rw;vkCmdPipelineBarrier(c,all,all,0,1,&q,0,nullptr,0,nullptr);VkBufferImageCopy r{};r.bufferOffset=N*k;r.imageSubresource=layer;r.imageExtent={W,H,1};vkCmdCopyImageToBuffer(c,i,VK_IMAGE_LAYOUT_GENERAL,b,1,&r);}};
struct Kayit{Gpu&g;VkBuffer b{};VkDeviceMemory m{};char*p{};std::ofstream o;std::ifstream i;static constexpr size_t N=size_t(W)*H*8;
  Kayit(Gpu&x):g(x){const char*k=std::getenv("KAYIT"),*y=std::getenv("OYNAT");if(k)o.open(k,std::ios::binary);if(y){i.open(y,std::ios::binary);require(i.good(),"OYNAT");}if(!k&&!y)return;
    VkBufferCreateInfo c{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};c.size=N*2;c.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT|VK_BUFFER_USAGE_TRANSFER_SRC_BIT;VK_OK(vkCreateBuffer(g.device,&c,nullptr,&b));VkMemoryRequirements r{};vkGetBufferMemoryRequirements(g.device,b,&r);g.allocate(r,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,m);VK_OK(vkBindBufferMemory(g.device,b,m,0));VK_OK(vkMapMemory(g.device,m,0,VK_WHOLE_SIZE,0,(void**)&p));}
  VkBufferImageCopy bol(unsigned k){VkBufferImageCopy r{};r.bufferOffset=N*k;r.imageSubresource=layer;r.imageExtent={W,H,1};return r;}
  void yaz(VkCommandBuffer c,VkImage im,unsigned k){if(!o.is_open())return;auto r=bol(k);vkCmdCopyImageToBuffer(c,im,VK_IMAGE_LAYOUT_GENERAL,b,1,&r);}
  void oku(unsigned n){if(i.is_open()){i.read(p,N*n);require(i.good(),"kayit bitti");}}
  void koy(VkCommandBuffer c,VkImage im,unsigned k){auto r=bol(k);vkCmdCopyBufferToImage(c,b,im,VK_IMAGE_LAYOUT_GENERAL,1,&r);}
  void bitir(unsigned n){if(o.is_open())o.write(p,N*n);}};
struct Kol{Sec q;Frame colour;std::unique_ptr<Stage> st;std::unique_ptr<Gir> gir,gec;std::ofstream out;std::string ad;Kol(Gpu&g):colour{g}{}};
int main(int ac,char**av)try{
  require(ac>7,"args");option("NR_RENODX_ROBUST","1");option("NR_RDX_CD","0");option("NR_RENODX_PROF","0");option("NR_RDX_SDR_INPLACE","1");
  Gpu gpu;gpu.open(false);const bool oyn=std::getenv("OYNAT")!=nullptr;std::unique_ptr<Net> netp;if(!oyn)netp=std::make_unique<Net>(gpu,av[1]);VkDescriptorPool bos{};Kayit kay(gpu);const unsigned S=std::atoi(av[4]),L=std::atoi(av[5]);
  for(int is=7;is<ac;++is){std::vector<Sec> grup;{std::stringstream q(av[is]);std::string x;while(std::getline(q,x,','))grup.push_back({x[0],float(std::atof(x.c_str()+1)),x});}
  if(std::ifstream(std::string(av[6])+"-"+grup.back().ad+".raw").good()){std::printf("var %s\n",av[is]);continue;}
  Depo depo(gpu);Frame motion{gpu},depth{gpu};StageConfig cfg{};cfg.shaders=av[2];cfg.width=cfg.nr_width=W;cfg.height=cfg.nr_height=H;
  auto init=[&](Frame&f,VkFormat t){cfg.frame_format=t;f.create(cfg,t);};
  init(motion,VK_FORMAT_R16G16_SFLOAT);init(depth,VK_FORMAT_R32_SFLOAT);
#ifdef HALF
  cfg.settings.linear_unit_nits=0.f;
#endif
  std::vector<std::unique_ptr<Kol>> kol;for(auto&q:grup){auto k=std::make_unique<Kol>(gpu);k->q=q;init(k->colour,CF);
    auto c=cfg;auto&s=c.settings;const bool cift=q.y=='O'||q.y=='S';s.passes_mode=q.y!='G';s.passes=q.y=='G'?unsigned(q.g):cift?2u:2u;s.fast_method=q.y=='E'?1u:0u;s.fast_interleaved_passes=2;s.fast_interleaved_preset=2;s.fast_strength=q.y=='G'?2.f:q.g;if(q.y=='E')s.fast_passes[0]=q.g;
#ifdef SADE_VAR
    s.fast_sade=q.y=='S'?(std::getenv("SADE")?std::atoi(std::getenv("SADE")):1):0;
    if(const char*kr=std::getenv("KARA"))s.sdr_black_restore=s.display_pedestal=unsigned(std::atoi(kr));
#endif
    k->st=std::make_unique<Stage>(gpu,c);k->gir=std::make_unique<Gir>(gpu);k->gec=std::make_unique<Gir>(gpu);k->ad=std::string(av[6])+"-"+q.ad+".raw";k->out.open(k->ad+".yarim",std::ios::binary);kol.push_back(std::move(k));}
  std::ifstream in(av[3],std::ios::binary);const size_t plane=size_t(W)*H*4;double ms=0;unsigned cnt=0,cnt2=0,esit=0;
  for(unsigned sc=0;sc<S;++sc)for(unsigned t=0;t<L;++t){
    auto rd=[&](Frame&d,unsigned l){require(d.pitch==W*4,"pitch");in.seekg(std::streamoff((size_t(sc)*L+t)*4+l)*std::streamoff(plane));in.read((char*)d.mapped,plane);require(in.good(),"frames");};
#ifdef HALF
    clockIndex=cnt2++ +60u*sc;
#endif
    for(auto&k:kol){
#ifdef HALF
      static std::vector<uint8_t> tmp(plane);static float lut[256];static bool l=false;if(!l){l=true;for(int i=0;i<256;++i)lut[i]=2.5375f*std::pow(i/255.f,2.2f);}
      in.seekg(std::streamoff((size_t(sc)*L+t)*4)*std::streamoff(plane));in.read((char*)tmp.data(),plane);require(in.good()&&k->colour.pitch==W*8,"fp16 girdi");
      auto*o=(_Float16*)k->colour.mapped;for(size_t i=0;i<plane;++i)o[i]=_Float16(i%4==3?1.f:lut[tmp[i]]);
#else
      rd(k->colour,0);
#endif
    }
    rd(motion,2);rd(depth,3);
    auto cmd=gpu.cmd;VK_OK(vkResetCommandBuffer(cmd,0));if(netp)VK_OK(vkResetDescriptorPool(gpu.device,netp->pool,0));kay.oku(t?1:2);
    VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};bi.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;VK_OK(vkBeginCommandBuffer(cmd,&bi));depo.ilk(cmd);
    auto mv=upload(motion),dp=upload(depth);std::vector<unsigned> cagri;
    for(size_t ki=0;ki<kol.size();++ki){auto&k=*kol[ki];StageFrame f{};f.reset=t==0;f.after_upscale=false;f.output=f.colour=upload(k.colour);if((k.q.y=='S'||(k.q.g>2.f&&k.q.y=='O'))&&!std::getenv("DERINLIKSIZ"))   // (urun gibi: derinlik her guc icin verilir, kullanip kullanmamak motorun isi)
        f.depth=dp;f.depth_inverted=false;f.depth_gain_only=true;
      f.fast_motion_available=true;f.motion=mv;f.motion_scale_x=1.f/W;f.motion_scale_y=1.f/H;unsigned calls=0;
      Stage::Network nw=[&](uint32_t pass,const auto&a,const auto&n,bool reset){require(calls<2||k.q.y=='G',"cagri");if(calls<2)k.gir->al(cmd,a.image,calls);if(calls<2&&!ki&&k.st->network_motion().history.image)k.gec->al(cmd,k.st->network_motion().history.image,calls);if(!ki&&oyn){depo.es(cmd);kay.koy(cmd,depo.im[calls],calls);depo.kop(cmd,depo.im[calls],n.image);}else if(!ki){netp->record(pass,a,n,k.st->network_motion(),f.motion,reset);if(calls<2){depo.kop(cmd,n.image,depo.im[calls]);kay.yaz(cmd,depo.im[calls],calls);depo.es(cmd);}}else depo.kop(cmd,depo.im[calls],n.image);++calls;};
      k.st->record(cmd,f,nw);cagri.push_back(calls);require(calls==cagri[0],"cagri sayisi");
#ifdef SADE_VAR
      require(int(k.st->sade_active())==(k.q.y!='S'?0:sizeof(k.st->sade_active())==4&&std::getenv("SADE")?std::atoi(std::getenv("SADE")):1),"calisan yontem");
#endif
      auto r=k.colour.image;transition(cmd,r,VK_IMAGE_LAYOUT_GENERAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,all,VK_ACCESS_MEMORY_WRITE_BIT,transfer,VK_ACCESS_TRANSFER_READ_BIT);
      VkBufferImageCopy bc{};bc.bufferOffset=k.colour.plane;bc.bufferRowLength=k.colour.pitch/k.colour.texel;bc.bufferImageHeight=H;bc.imageExtent={W,H,1};bc.imageSubresource=layer;vkCmdCopyImageToBuffer(cmd,r,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,k.colour.staging,1,&bc);}
    VkMemoryBarrier vis{VK_STRUCTURE_TYPE_MEMORY_BARRIER};vis.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;vis.dstAccessMask=VK_ACCESS_HOST_READ_BIT;vkCmdPipelineBarrier(cmd,transfer,VK_PIPELINE_STAGE_HOST_BIT,0,1,&vis,0,nullptr,0,nullptr);
    VK_OK(vkEndCommandBuffer(cmd));VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO};si.commandBufferCount=1;si.pCommandBuffers=&cmd;
    auto t0=std::chrono::steady_clock::now();VK_OK(vkQueueSubmit(gpu.queue,1,&si,VK_NULL_HANDLE));VK_OK(vkQueueWaitIdle(gpu.queue));kay.bitir(std::min(2u,cagri[0]));{static std::ofstream gy;static bool ilk=true;if(ilk){ilk=false;if(const char*e=std::getenv("GIRYAZ"))gy.open(e,std::ios::binary);}if(gy.is_open())gy.write(kol[0]->gir->p,Gir::N*std::min(2u,cagri[0]));}{static std::ofstream gz;static bool ilk2=true;if(ilk2){ilk2=false;if(const char*e=std::getenv("GECMISYAZ"))gz.open(e,std::ios::binary);}if(gz.is_open())gz.write(kol[0]->gec->p,Gir::N*std::min(2u,cagri[0]));}ms+=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t0).count();++cnt;
    for(size_t ki=0;ki<kol.size();++ki){auto&k=*kol[ki];if(ki){require(!std::memcmp(k.gir->p,kol[0]->gir->p,Gir::N*std::min(2u,cagri[0])),"ag girdisi farkli: "+k.q.ad+" sahne "+std::to_string(sc)+" kare "+std::to_string(t));++esit;}
      std::vector<uint8_t> row(size_t(W)*H*3);
#ifdef HALF
      {const auto*o=(const _Float16*)(k.colour.mapped+k.colour.plane);for(size_t i=0;i<size_t(W)*H;++i)for(int c=0;c<3;++c){float x=float(o[i*4+c])/2.5375f;require(std::isfinite(x),"sonsuz");row[i*3+c]=uint8_t(std::lround(255.f*std::pow(std::min(std::max(x,0.f),1.f),1/2.2f)));}}
#else
      for(size_t i=0;i<size_t(W)*H;++i)std::memcpy(&row[i*3],k.colour.mapped+k.colour.plane+i*4,3);
#endif
      k.out.write((char*)row.data(),row.size());}
    if(cnt%10==0){std::printf("%s %u/%u ms=%.0f\n",av[is],cnt,S*L,ms/cnt);std::fflush(stdout);}
  }
  for(auto&k:kol){k->out.close();require(k->out.good(),"yazma");std::rename((k->ad+".yarim").c_str(),k->ad.c_str());}
  std::printf("BITTI %s kare=%u ms=%.0f ayni_ag_girdisi=%u\n",av[is],cnt,ms/cnt,esit);std::fflush(stdout);
  kol.clear();if(netp){for(int k=1;k<9;++k)netp->rt->release_feature(k);netp->rt->forget_history();}}
}catch(const std::exception&e){std::fprintf(stderr,"HATA %s\n",e.what());return 1;}
