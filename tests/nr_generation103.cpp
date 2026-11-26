#include "dlssnr/backend/NrLiveSwitch.h"
#include "dlssnr/backend/NrFrameReceipt.h"
#include <iostream>
using namespace DlssNr::Backend;
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    if (std::string_view(argv[1]) == "model") {
        Live::Owner owner;
        owner.Follow({1,1});
        owner.Advance({Kind::Daniel,1},true,[](auto){return true;});
        const auto original = owner.Epoch();
        unsigned prepares=0;
        owner.Advance({Kind::Daniel,2},false,[&](auto){++prepares;return true;});
        if (prepares || !owner.Draining() || owner.Accepted().generation==2) {
            std::cerr<<"new model accepted or prepared before old submission drained\n";return 1;
        }
        owner.Advance({Kind::Daniel,2},true,[&](auto){++prepares;return true;});
        if(prepares!=1 || owner.Epoch()==original) return 1;
        return 0;
    }
    NrFrameReceipt receipt;
    receipt.cookie=7;receipt.contextGeneration=3;receipt.listIdentity=5;receipt.queueIdentity=8;
    receipt.ReturnedDispatch(0);receipt.sourceSubstituted=true;receipt.copyRecorded=true;
    receipt.SetError("restoring the source failed");
    if(receipt.HasPublicOutput()) {std::cerr<<"failed partial recording exposed a public output\n";return 1;}
    return 0;
}
