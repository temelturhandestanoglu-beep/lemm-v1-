// Run in a native x64 MSVC developer prompt (see windows.ps1). No bridge or GPU.
#include "../../OptiScaler/diagnostics/FaultEvidence.cpp"
#include <cassert>
#include <cstdio>
namespace BuildInfo {
const char* ProductVersion(){return "HF6 native fixture";}
const char* SourceRevision(){return "unknown";}
}
using namespace Lemmylevni::Diagnostics::FaultEvidence;
int main(int argc,char** argv){
    if(argc!=2)return 2;
    if(std::strcmp(argv[1],"kill")==0){
        InitializeNative();
        if(Availability()!=RecorderStatus::Ready)return 3;
        auto s=Begin(SiteId::BridgeBinding,EvidenceClass::ExternalSdk);
        if(!s.invocation)return 4;
        std::wprintf(L"%ls\n",CapturePath());std::fflush(stdout);Sleep(INFINITE);return 5;
    }
    // No backend installed: standalone proxy/host callers succeed with empty observations.
    SetLastError(0x1234);
    BindBridge(123,42);
    assert(!Begin(SiteId::BridgeBinding,EvidenceClass::Ipc).invocation && GetLastError()==0x1234);
    EXCEPTION_RECORD er{}; EXCEPTION_POINTERS p{&er,nullptr};
    auto base=reinterpret_cast<void*>(uintptr_t(0x100000));
    er.ExceptionCode=EXCEPTION_IN_PAGE_ERROR;er.NumberParameters=3;er.ExceptionInformation[1]=uintptr_t(base)+sizeof(Wire::Mapping)-1;
    assert(Filter(&p,base)==EXCEPTION_EXECUTE_HANDLER);
    ++er.ExceptionInformation[1];assert(Filter(&p,base)==EXCEPTION_CONTINUE_SEARCH);
    er.ExceptionInformation[1]=uintptr_t(base);er.NumberParameters=2;assert(Filter(&p,base)==EXCEPTION_CONTINUE_SEARCH);
    er.NumberParameters=3;er.ExceptionCode=EXCEPTION_ACCESS_VIOLATION;assert(Filter(&p,base)==EXCEPTION_CONTINUE_SEARCH);
    if(std::strcmp(argv[1],"stop")==0){
        Stop();InitializeNative();assert(Availability()==RecorderStatus::Stopped && CapturePath()[0]==0);return 0;
    }
    if(std::strcmp(argv[1],"unavailable")==0){
        // windows.ps1 places regular files at both candidate directory names.
        InitializeNative();assert(Availability()==RecorderStatus::Unavailable && !CapturePath()[0]);return 0;
    }
    InitializeNative();assert(Availability()==RecorderStatus::Ready && GetLastError()==0x1234);
    FILETIME birth{},exit{},kernel{},user{};assert(GetProcessTimes(GetCurrentProcess(),&birth,&exit,&kernel,&user));
    assert(QueryOwner(GetCurrentProcessId(),Number(birth))==Owner::Live);
    assert(QueryOwner(GetCurrentProcessId(),Number(birth)+1)==Owner::Unknown);
    auto snapshot=std::make_unique<Snapshot>();
    SetLastError(997);
    Scope outer(SiteId::BridgeBinding,EvidenceClass::ExternalSdk);
    outer.Returned(ResultDomain::HResult,1,true);
    assert(ReadSnapshot(*snapshot) && GetLastError()==997);
    unsigned bindings=0;
    for(const auto& slot:snapshot->history) if(slot.committed && slot.record.kind==EventKind::BridgeBinding)++bindings;
    assert(bindings==1);
    Stop();assert(!ReadSnapshot(*snapshot) && GetLastError()==997);
    std::puts("PASS native x64; LastError, direct no-journal, PID/birth, filter, stop");return 0;
}
