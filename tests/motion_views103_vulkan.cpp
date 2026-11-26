#include "f5_vulkan_dispatch.h"

// The diagnostic pass samples one real guide, an optional colour and the UINT cut texture.
// Compare output pixels after changing the same bound resource on the same pipeline.
int main(int argc, char** argv) {
    try {
        need(argc == 2, "SPIR-V path required");
        Run run;
        constexpr unsigned w=120,h=40;
        auto cb=run.buffer(128, VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT);
        run.buffers.push_back(cb);
        for (unsigned i=0;i<9;++i)
            run.image(w,h,i==2 ? VK_FORMAT_R32_UINT : VK_FORMAT_R32G32B32A32_SFLOAT,i==2?4:16);
        run.setup(argv[1],"main");
        auto* params=static_cast<unsigned*>(cb.data);
        auto* field=static_cast<float*>(run.images[0].transfer.data);
        auto* picture=static_cast<float*>(run.images[1].transfer.data);
        auto* cut=static_cast<unsigned*>(run.images[2].transfer.data);
        auto* output=static_cast<float*>(run.images[8].transfer.data);
        params[0]=w;params[1]=h;params[3]=1;
        reinterpret_cast<float*>(params)[20]=reinterpret_cast<float*>(params)[21]=1.f;
        params[14]=1;params[4]=1;params[6]=9;params[8]=17;params[10]=3;params[12]=1;
        for(unsigned i=0;i<w*h;++i)picture[i*4]=0.65f;
        for(unsigned view=0;view<7;++view) {
            params[2]=view;
            run.execute((w+7)/8,(h+7)/8);
            std::vector<float> before(output,output+w*h*4);
            for(unsigned i=0;i<w*h;++i) {
                field[i*4]=float(view+1);field[i*4+1]=2;
                field[i*4+3]=0.92f;picture[i*4]=0.85f;
            }
            cut[0]=1;params[6]=8;
            run.execute((w+7)/8,(h+7)/8);
            need(!std::equal(before.begin(),before.end(),output),"view ignored changing evidence");
            const auto pixel=output+4*(w*h-1);
            auto near=[](float a,float b){return std::abs(a-b)<0.002f;};
            if(view<2) {
                const float x=float(view+1),speed=std::sqrt(x*x+4);
                need(near(pixel[0],(speed+x)/32.f) && near(pixel[1],(speed+2)/32.f),"wrong motion direction/magnitude");
            }else if(view==2) {
                need(near(pixel[0],0.92f) && near(pixel[1],0.92f),"confidence is not estimator evidence alpha");
            }else if(view==3 || view==4) {
                need(near(pixel[0],1.f) && near(pixel[2],1.f),"depth/mask raw channel mismatch");
            }else if(view==5) {
                need(near(pixel[0],1.f) && near(pixel[1],0.16f),"scene flag not read as UINT");
            }else need(near(pixel[0],0.85f) && near(pixel[1],0.f),"identity backdrop not current colour");
            if(view==6) {
                // The text separately responds to identity, without another image change.
                before.assign(output,output+w*h*4);params[6]=9;
                run.execute((w+7)/8,(h+7)/8);
                need(!std::equal(before.begin(),before.end(),output),"identity ignored frame ID");
                for(auto word:{5,7,9,11,12}) {
                    before.assign(output,output+w*h*4);
                    params[word]^=0x80000000u;
                    run.execute((w+7)/8,(h+7)/8);
                    need(!std::equal(before.begin(),before.end(),output),"identity truncated high bits or viewport");
                }
            }
            std::fill(field,field+w*h*4,0);std::fill(picture,picture+w*h*4,0);
            cut[0]=0;params[6]=9;
            std::cout<<"PASS view "<<view<<" texture readback\n";
        }
        params[2]=4;params[3]=0;
        run.execute((w+7)/8,(h+7)/8);
        const auto unavailable=std::vector<float>(output,output+w*h*4);
        params[3]=1;run.execute((w+7)/8,(h+7)/8);
        need(!std::equal(unavailable.begin(),unavailable.end(),output),"missing depth shown as zero depth");
        std::cout<<"PASS unavailable\n";
        // Native SL subrect + declared normalized-to-pixel scale. Pixels outside
        // the tagged rectangle contain deliberately different motion evidence.
        params[2]=0;params[3]=1;params[16]=20;params[17]=8;params[18]=60;params[19]=24;
        reinterpret_cast<float*>(params)[20]=4.f;reinterpret_cast<float*>(params)[21]=-2.f;
        for(unsigned y=0;y<h;++y)for(unsigned x=0;x<w;++x){auto* v=field+4*(y*w+x);
            v[0]=x>=20 && x<80 && y>=8 && y<32?1.f:200.f;v[1]=2.f;}
        run.execute((w+7)/8,(h+7)/8);
        const float speed=std::sqrt(32.f);
        for(auto pixel:{0u,w*h-1}){
            need(std::abs(output[pixel*4]-(speed+4.f)/32.f)<.002f &&
                 std::abs(output[pixel*4+1]-(speed-4.f)/32.f)<.002f,"native crop or signed scale ignored");
        }
        std::cout<<"PASS native crop and signed motion scale\n";
        params[2]=5;params[22]=1;params[23]=1;cut[0]=0;
        run.execute((w+7)/8,(h+7)/8);need(output[0]>.99f,"native reset constant ignored");
        params[23]=0;cut[0]=1;
        run.execute((w+7)/8,(h+7)/8);need(output[0]<.05f,"native reset used unrelated cut texture");
        std::cout<<"PASS native reset evidence\n";
    } catch (const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
}
