// fark1472.cpp : 1472x480'de ozetleri ayri cikan iki dizide V2 ile V3'un ekrandaki ayriligi (kac deger, en cok kac basamak)
#include "sade217.cpp"
int main(int argc,char** argv) try
{
    require(argc>=3,"arguman"); option("NR_RENODX_ROBUST","1"); option("NR_RDX_CD","0"); option("NR_RENODX_PROF","0"); option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu; gpu.open(false); Surrogate net(gpu,argv[1]); Tap tap(gpu);
    const std::pair<Setup,float> d[]={{{"runner",true,false,0,false,5},2.f},{{"unsettled-derinliksiz",false,false,0,false,5,true},3.f}};
    for(const auto&[u,g]:d){ const auto a=play(gpu,net,tap,argv[2],std::vector<Choice>(Length,{Rule(2),g}),0,Length,u), b=play(gpu,net,tap,argv[2],std::vector<Choice>(Length,{Rule(3),g}),0,Length,u);
        size_t say=0,top=0; int cok=0; for(unsigned i=0;i<Length;++i) for(size_t k=0;k<a.rgb[i].size();++k){int f=std::abs(int(a.rgb[i][k])-int(b.rgb[i][k])); say+=f>0; cok=std::max(cok,f); ++top;}
        std::printf("%s %.1f: V2 ile V3 arasinda %zu / %zu deger farkli, en cok %d basamak\n",u.name,g,say,top,cok); std::fflush(stdout); }
    return 0;
}
catch(const std::exception&e){std::fprintf(stderr,"HATA %s\n",e.what());return 1;}
