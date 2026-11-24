#include <DanielFastFrame.h>
#include <cassert>
#include <array>
#include <cstring>

using namespace DlssNr::Backend::DanielFast;
struct Image { int identity; };
struct Frame { Image *colour, *motion, *depth, *exposure; };

int main(int argc, char** argv)
{
    assert(argc==2);
    if (std::strcmp(argv[1],"transfer")==0) {
        for (auto format : {DXGI_FORMAT_R8G8B8A8_UNORM,DXGI_FORMAT_B8G8R8A8_UNORM,
                            DXGI_FORMAT_R8G8B8A8_TYPELESS,DXGI_FORMAT_R10G10B10A2_UNORM,
                            DXGI_FORMAT_R16G16B16A16_FLOAT,DXGI_FORMAT_UNKNOWN})
            assert(!EncodedNgxInput(true,format));
        for (auto format : {DXGI_FORMAT_R8G8B8A8_UNORM_SRGB,DXGI_FORMAT_B8G8R8A8_UNORM_SRGB}) {
            assert(EncodedNgxInput(true,format));
            assert(!EncodedNgxInput(false,format));
        }
    } else {
        Image target{77}, other{55}, sameImageViaOtherInterface{77};
        auto same=[](Image* a,Image* b){return a->identity==b->identity;};
        for (unsigned i=0;i<=6;++i) {
            std::array<Image*,6> input;input.fill(&other);
            if (i<6) input[i]=&sameImageViaOtherInterface;
            Frame f{input[0],input[3],input[4],input[5]};
            assert(AliasesFrame(&target,f,input[1],input[2],same)==(i<6));
        }
        Frame empty{};
        assert(!AliasesFrame((Image*)nullptr,empty,(Image*)nullptr,(Image*)nullptr,same));
    }
}
