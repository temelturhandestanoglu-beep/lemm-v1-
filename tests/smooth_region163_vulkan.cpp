// Dispatches unmodified production Smooth HLSL translated to SPIR-V.
// Real image/sampler/group execution on CPU Vulkan; not D3D12, a physical GPU, upstream Match or game FPS.
#include "f5_vulkan_dispatch.h"

float Half(uint16_t bits){return float(std::bit_cast<_Float16>(bits));}
uint16_t Bits(float value){return std::bit_cast<uint16_t>(_Float16(value));}
float Stored(float value){return Half(Bits(value));}
float Luma(unsigned r,unsigned g,unsigned b){return float(r)/255.f*.299f+float(g)/255.f*.587f+float(b)/255.f*.114f;}
struct Case{const char* name;int mode;bool depth;int radius;};
int main(int argc,char** argv){try{
 need(argc==3,"SPIR-V file and bounded/reproduces expectation required");
 const std::string expected=argv[2];need(expected=="bounded"||expected=="reproduces","unknown expectation");
 const bool baseline=expected=="reproduces";
 Run run;
 // t0 FlowIn, t1 GuideLuma, t2 CameraPrevious, t3 History, t4 SceneDepth,
 // t5 GlobalFlow, t6 unused CutFlag, t7 LastAge, u0 OutFlow. All actual flow textures use FP16.
 run.image(16,16,VK_FORMAT_R16G16B16A16_SFLOAT,8);
 run.image(16,16,VK_FORMAT_R32_SFLOAT,4);run.image(16,16,VK_FORMAT_R32_SFLOAT,4);
 run.image(16,16,VK_FORMAT_R16G16B16A16_SFLOAT,8);run.image(16,16,VK_FORMAT_R32_SFLOAT,4);
 run.image(4,1,VK_FORMAT_R16G16B16A16_SFLOAT,8);run.image(1,1,VK_FORMAT_R32_UINT,4);
 run.image(16,16,VK_FORMAT_R8_UINT,1);run.image(16,16,VK_FORMAT_R16G16B16A16_SFLOAT,8);
 run.buffers.push_back(run.buffer(128,VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT));
 run.setup(argv[1]);
 const Case cases[]={{"tiny-weight",0,false,4},{"tiny-weight-depth",0,true,4},{"tiny-weight-radius1",0,false,1},
   {"mixed-subthreshold",1,false,4},{"normal-coherent",2,false,4},{"hole-fill-four",3,false,4},
   {"opposite-cancel",4,false,4},{"zero-weight",5,false,4},{"threshold-below",6,false,4},{"threshold-above",7,false,4}};
 unsigned checks=0;
 for(const auto& test:cases){
  for(auto& image:run.images)std::memset(image.transfer.data,0,image.transfer.bytes);
  auto* flow=static_cast<uint16_t*>(run.images[0].transfer.data);
  auto* luma=static_cast<float*>(run.images[1].transfer.data);
  auto* previous=static_cast<float*>(run.images[2].transfer.data);
  auto* depth=static_cast<float*>(run.images[4].transfer.data);
  const float below=Stored(.049f),above=Stored(.0501f),tiny=(Luma(0,79,255)+Luma(0,0,54))*.25f;
  auto set=[&](unsigned x,unsigned y,float vx,float vy,float z,float support){size_t i=(y*16+x)*4;
   flow[i]=Bits(vx);flow[i+1]=Bits(vy);flow[i+2]=Bits(z);flow[i+3]=Bits(support);};
  for(unsigned y=0;y<16;++y)for(unsigned x=0;x<16;++x){
   if(test.mode==2)set(x,y,8,3,.5f,.8f);
   else set(x,y,(test.mode==3||test.mode==4||test.mode==6||test.mode==7)?0:below,0,0,0);
   previous[y*16+x]=2.f/255.f;depth[y*16+x]=1;
  }
  const int offsets[8][2]={{-4,-4},{0,-4},{4,-4},{-4,0},{4,0},{-4,4},{0,4},{4,4}};
  if(test.mode!=2)for(int k=0;k<8;++k){unsigned x=8+offsets[k][0],y=8+offsets[k][1];
   if(test.mode==0){set(x,y,k<4?above:below,0,k<4?0:.25f,.5f);luma[y*16+x]=k<4?tiny:0;}
   if(test.mode==1)set(x,y,k<4?Stored(.06f):below,0,.25f,.5f);
   if(test.mode==3)set(x,y,k<4?2:0,0,.25f,.5f);
   if(test.mode==4)set(x,y,k<4?2:-2,0,.25f,.5f);
   if(test.mode==5){set(x,y,2,0,.25f,.5f);luma[y*16+x]=.08f;}
   if(test.mode==6||test.mode==7)set(x,y,k<4?Stored(test.mode==6?.05f:.05002f):0,0,.25f,.5f);
  }
  std::memcpy(run.images[3].transfer.data,flow,run.images[0].transfer.bytes);
  std::array<uint32_t,32> constants{};
  auto u=[&](unsigned slot,uint32_t value){constants[slot]=value;};
  auto f=[&](unsigned slot,float value){constants[slot]=std::bit_cast<uint32_t>(value);};
  u(0,16);u(1,16);u(2,16);u(3,16);u(4,test.radius);f(7,1);u(11,test.depth);u(12,16);u(13,16);
  u(14,1);u(15,2);u(21,8);u(22,1);f(23,1.f/255.f);u(25,1);f(26,.06f);f(27,8);
  std::memcpy(run.buffers[0].data,constants.data(),sizeof constants);
  run.execute();
  const auto* out=static_cast<const uint16_t*>(run.images[8].transfer.data);
  const size_t centre=(8*16+8)*4;const float x=Half(out[centre]),y=Half(out[centre+1]);
  const bool finite=std::isfinite(x)&&std::isfinite(y);
  const bool bounded=finite&&std::abs(x)<=32&&std::abs(y)<=32;
  unsigned invalid=0;float maximum=0;
  for(size_t i=0;i<256;++i){float a=Half(out[i*4]),b=Half(out[i*4+1]);
   if(!std::isfinite(a)||!std::isfinite(b)||std::abs(a)>32||std::abs(b)>32)++invalid;
   if(std::isfinite(a)&&std::isfinite(b))maximum=std::max(maximum,std::max(std::abs(a),std::abs(b)));
  }
  std::cout<<std::setprecision(10)<<"case="<<test.name<<" x="<<x<<" y="<<y<<" structure="<<Half(out[centre+2])
    <<" support="<<Half(out[centre+3])<<" finite="<<(finite?"true":"false")<<" bounded="<<(bounded?"true":"false")
    <<" invalid_pixels="<<invalid<<" max_abs="<<maximum<<" regional_luma="<<(test.mode==0?tiny:(test.mode==5?.08f:0))<<"\n";
  if(test.mode==0){
   if(baseline)need(finite&&!bounded&&x>2560,"baseline did not reproduce finite raw flow escape");
   else need(bounded&&invalid==0&&std::abs(x)<=above+2e-5f,"fixed Smooth escaped the input envelope");
  }else if(test.mode==1){
   if(baseline)need(x>Stored(.06f)+1e-3f,"baseline did not reproduce mixed-subthreshold speed inflation");
   else need(bounded&&x<=Stored(.06f)+2e-5f,"fixed mixed-subthreshold result exceeds input speed");
  }else{
   need(bounded&&invalid==0,"control produced invalid flow");
   if(test.mode==2)need(x==8&&y==3,"normal coherent motion changed");
   if(test.mode==3)need(x==2&&y==0,"coherent hole fill lost its speed");
   if(test.mode==4)need(std::abs(x)<1e-5f&&std::abs(y)<1e-5f,"opposing directions did not cancel");
   if(test.mode==5)need(x==below,"zero-weight fallback changed");
   if(test.mode==6)need(std::abs(x-.02169799805f)<.0001f,"below-threshold control changed");
   if(test.mode==7)need(std::abs(x-.03588867188f)<.0001f,"above-threshold control changed");
  }
  ++checks;
 }
 std::cout<<"PASS expectation="<<expected<<" cases="<<checks<<" software_vulkan=true physical_gpu=false upstream_match=false game_fps=false\n";
 return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
