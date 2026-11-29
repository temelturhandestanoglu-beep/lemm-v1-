#include "OptiScaler/diagnostics/FaultEvidence.h"
int main(){
    using namespace Lemmylevni::Diagnostics::FaultEvidence;
    BindBridge(1,2);
    Scope s(SiteId::BridgeBinding,EvidenceClass::Ipc);
    s.Returned(ResultDomain::Boolean,1,true);
    return int(Availability()!=RecorderStatus::Uninitialized);
}
