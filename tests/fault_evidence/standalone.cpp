#include "OptiScaler/diagnostics/HostProgress.h"
int main(){
    using namespace Lemmylevni::Diagnostics::FaultEvidence;
    namespace HP=Lemmylevni::Diagnostics::HostProgress;
    static_assert(sizeof(HP::Shared)==320);
    int calls=0;
    if(HP::OriginalPresent({HP::PresentPath::Nested,true,false},nullptr,[&]{++calls;return 1;})!=1 || calls!=1)return 2;
    BindBridge(1,2);
    Scope s(SiteId::BridgeBinding,EvidenceClass::Ipc);
    s.Returned(ResultDomain::Boolean,1,true);
    return int(Availability()!=RecorderStatus::Uninitialized);
}
