#include "mochi110_allocation_ledger.hpp"
#include "nr_renodx.hpp"
using namespace alloc_test;
static void stage(const char* shaders,bool hdr,size_t api_fault,long cpu_fault) {
    s.reset(api_fault);
    nr::HostDevice host;host.device=device();host.physical=handle<VkPhysicalDevice>(13);
    nr::renodx::StageConfig cfg;cfg.shaders=shaders;cfg.width=1920;cfg.height=1080;cfg.nr_width=1280;cfg.nr_height=720;
    cfg.frame_format=VK_FORMAT_R16G16B16A16_SFLOAT;cfg.hdr_flag=hdr;cfg.present=hdr?3:1;
    cfg.first_format=VK_FORMAT_R32G32B32A32_SFLOAT;
    // Count/fault real file, vector, string and map allocations in the actual constructor.
    cpp_at=cpu_fault;cpp_calls=0;bool caught=false;
    try {nr::renodx::Stage owned(host,cfg);}
    catch(const std::exception&){caught=true;}
    cpp_at=-1;
    require(caught==(api_fault!=0||cpu_fault>0),"Stage construction outcome changed");
    if(api_fault)require(s.injected,"Vulkan fault site was not reached");
    if(cpu_fault>0)require(cpp_failed,"CPU allocation fault site was not reached");
    require(!s.submits,"Stage constructor unexpectedly submitted GPU work");empty();
}
int main(int argc,char** argv){try{
    require(argc==3,"case and shader directory required");const std::string name=argv[1];
    const bool hdr=name.find("hdr")!=std::string::npos;
    stage(argv[2],hdr,0,0);const size_t api=s.api_calls;const long cpu=cpp_calls;
    if(name.find("gpu")!=std::string::npos)for(size_t i=1;i<=api;++i)stage(argv[2],hdr,i,-1);
    else if(name.find("cpu")!=std::string::npos)for(long i=1;i<=cpu;++i)stage(argv[2],hdr,0,i);
    stage(argv[2],hdr,0,-1); // clean retry after every partial constructor path
    std::cout<<"PASS "<<name<<" api_sites="<<api<<" cpu_sites="<<cpu<<'\n';return 0;
}catch(const std::exception& e){cpp_at=-1;std::cerr<<"FAIL "<<(argc>1?argv[1]:"case")<<": "<<e.what()<<" live="<<s.live()<<" invalid="<<s.violations<<" fault="<<s.fail_api<<'\n';return 1;}}
