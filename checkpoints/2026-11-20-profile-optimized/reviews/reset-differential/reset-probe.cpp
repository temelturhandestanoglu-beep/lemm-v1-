#include "OptiScaler/dlssnr/backend/LemmylevniPageSettings.h"
#include "OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h"
#include <fstream>
#include <iostream>
#include <iterator>
using namespace DlssNr::LemmylevniControls;
int main(int argc,char** argv) {
    if(argc!=2)return 2;
    std::ifstream file(argv[1],std::ios::binary);
    const std::string shipped(std::istreambuf_iterator<char>(file),{});
    if(shipped.find("Optimized = 1")==std::string::npos)return 3;
    struct Case {const char* label;std::string ini;};
    unsigned lostExplicit=0;
    for(const auto& c:std::vector<Case>{{"shipped",shipped},{"explicit false","[Network]\nModel=experimental\nOptimized=false\n"},
                                        {"alias only","[Network]\nModel=OpTiMiZeD\n"},{"no preference","[Network]\nModel=Small\n"}}) {
        std::string text=c.ini; auto view=ReadOptions(text);bool hostReset=false;
        const auto before=lemmy::Parse(lemmy::document::Lines(text));
        const bool ok=ResetPage(view,[&](const Options& defaults){
            const auto changes=Updates(defaults,nullptr);
            if(!changes)return false;
            text=lemmy::document::Update(text,*changes);return true;
        },[&]{hostReset=true;});
        const auto after=lemmy::Parse(lemmy::document::Lines(text));
        std::cout<<c.label<<": preference "<<before.optimizedWanted<<" -> "<<after.optimizedWanted<<", reset model "<<after.model<<"\n";
        if(!ok||!hostReset||after.model!=lemmy::kOld)return 4;
        if(std::string(c.label)=="shipped" && !after.optimizedWanted)++lostExplicit;
    }
    return lostExplicit?17:0;
}
