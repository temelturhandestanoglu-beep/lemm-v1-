#include "../OptiScaler/dlssnr/backend/LegacyModePolicy.h"
#include <cassert>
#include <iostream>
int main()
{
    using namespace DlssNr::LegacyModes;
    const Live ordinary {false, true, true, false};
    const auto nr=PlanFor(Mode::NrOnly, ordinary), fg=PlanFor(Mode::MfgOnly, ordinary), both=PlanFor(Mode::Combined, ordinary);
    assert(nr.allowed && nr.nr && !nr.mfg && nr.frontend && !nr.restart);
    assert(fg.allowed && !fg.nr && fg.mfg && fg.frontend && !fg.restart);
    assert(both.allowed && both.nr && both.mfg && both.frontend && !both.restart);
    for(auto mode:{Mode::NrOnly,Mode::MfgOnly,Mode::Combined}) {
        auto upscaled=ordinary;upscaled.upscaler=true;
        assert(!PlanFor(mode,upscaled).allowed);
        auto external=ordinary;external.external=true;
        assert(PlanFor(mode,external).restart);
        auto noFrontend=ordinary;noFrontend.frontend=false;
        assert(PlanFor(mode,noFrontend).restart);
    }
    auto other=ordinary;other.xefgRoute=false;
    assert(!PlanFor(Mode::NrOnly,other).restart);
    assert(PlanFor(Mode::MfgOnly,other).restart);
    assert(PlanFor(Mode::Combined,other).restart);
    assert(!PlanFor(static_cast<Mode>(99),ordinary).allowed);
    assert(Selected(true,false,true)==0 && Selected(false,true,true)==1 && Selected(true,true,true)==2);
    assert(Selected(false,false,true)==-1 && Selected(true,true,false)==-1);
    std::cout << "Bağımsız NR/XeMFG profil istekleri, yükselticili oyun reddi ve yeniden başlatma politikası geçti\n";
}
