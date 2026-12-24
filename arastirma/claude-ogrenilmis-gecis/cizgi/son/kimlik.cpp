// kimlik.cpp : bir motorun (nr_renodx.cpp) ve golgelendirici klasorunun butun ciktisinin ozeti: ekran, aga giren resim, sifirlama bayraklari.
// Ayni kaynak dort motorla derlenir (470134b9 yayimlanan, ea986d71 = V1, f62a7741 = V2, b744cd7f = V3 ve yeni agac); ozetler karsilastirilir.
#include "sade217.cpp"
#include <cstring>
static uint64_t ozet(uint64_t h, const void* p, size_t n) { const uint8_t* b=(const uint8_t*)p; size_t i=0; for(;i+8<=n;i+=8){uint64_t v; std::memcpy(&v,b+i,8); h=(h^v)*0x9E3779B97F4A7C15ull; h^=h>>29;} for(;i<n;++i) h=(h^b[i])*0x100000001B3ull; return h; }
int main(int argc,char** argv) try
{
    // kimlik net.spv spv KURAL(0 ortak, 1 2 3 Sade, 4 Ekstrapolasyon) [az]
    require(argc>=4,"arguman"); option("NR_RENODX_ROBUST","1"); option("NR_RDX_CD","0"); option("NR_RENODX_PROF","0"); option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu; gpu.open(false); Surrogate net(gpu,argv[1]); Tap tap(gpu); const Rule r=Rule(std::atoi(argv[3])); const bool az=argc>4;
    const Setup setups[]={{"plain"},{"guided",true},{"dropouts",true,true},{"natural",true,false,1},{"cinematic",true,false,2},{"natural-derinliksiz",false,false,1},
        {"light",true,false,0,true},{"wall",true,false,0,false,1},{"figure",true,false,0,false,2},{"pan",false,false,0,false,3},{"runner",true,false,0,false,5},{"unsettled",true,false,0,false,5,true},{"unsettled-derinliksiz",false,false,0,false,5,true}};
    for(const auto& u:setups) for(float g:{1.f,1.7f,2.f,2.6f,3.f})
    {
        const bool sabit=u.light||u.wall; if(az&&((g!=2.f&&g!=3.f)||!sabit)) continue; const unsigned n=sabit?Length:N;
        const auto p=play(gpu,net,tap,argv[2],std::vector<Choice>(n,{r,g}),0,n,u); uint64_t a=1,b=1,c=1; unsigned s=0;
        for(unsigned i=0;i<n;++i){a=ozet(a,p.rgb[i].data(),p.rgb[i].size()); for(auto&q:p.inputs[i])b=ozet(b,q.data(),q.size()); for(bool z:p.restarts[i])c=c*31+z+1; s+=p.version[i]!=0;}
        std::printf("%-22s %.1f ekran %016llx ag %016llx bayrak %llx sade %u/%u\n",u.name,g,(unsigned long long)a,(unsigned long long)b,(unsigned long long)c,s,n);
    }
    return 0;
}
catch(const std::exception&e){std::fprintf(stderr,"HATA %s\n",e.what());return 1;}
