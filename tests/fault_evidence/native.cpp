// Run in a native x64 MSVC developer prompt (see windows.ps1). No bridge or GPU.
#include "native_injections.h"
#define QueryPerformanceCounter NativeFixture::SampleClock
#define CreateFileMappingW NativeFixture::Section
#define CreateFileW NativeFixture::Open
#include "../../OptiScaler/diagnostics/FaultEvidence.cpp"
#undef CreateFileW
#undef CreateFileMappingW
#undef QueryPerformanceCounter
#include <fstream>
#include <cassert>
#include <cstdio>
namespace BuildInfo {
const char* ProductVersion(){return "HF6 native fixture";}
const char* SourceRevision(){return "unknown";}
}
using namespace Lemmylevni::Diagnostics::FaultEvidence;
namespace {
void RaiseDuringInit(Wire::Mapping* address,const Header&) noexcept {
    NativeFixture::InPage(reinterpret_cast<ULONG_PTR>(address));
}
bool OutsidePropagates(Adapter::Call& call) noexcept {
    __try { Guarded(call); }
    __except(GetExceptionCode()==EXCEPTION_IN_PAGE_ERROR?EXCEPTION_EXECUTE_HANDLER:EXCEPTION_CONTINUE_SEARCH) {return true;}
    return false;
}
void MakeFile(const std::filesystem::path& dir,const Header& h){
    auto data=std::make_unique<Wire::Mapping>();
    Wire::Initialize(*data,h);
    std::ofstream f(dir/Name(h),std::ios::binary);assert(f);
    f.write(reinterpret_cast<const char*>(data.get()),sizeof(*data));assert(f);
}
void RetentionCase(){
    std::filesystem::path dir=L"retention-257";
    assert(std::filesystem::create_directory(dir));
    wchar_t executable[32768]{};assert(GetModuleFileNameW(nullptr,executable,32768));
    std::wstring command=L"\""+std::wstring(executable)+L"\" quit";
    STARTUPINFOW si{};si.cb=sizeof(si);PROCESS_INFORMATION child{};
    assert(CreateProcessW(executable,command.data(),nullptr,nullptr,FALSE,0,nullptr,nullptr,&si,&child));
    Handle process(child.hProcess),thread(child.hThread);
    assert(WaitForSingleObject(process.h,10000)==WAIT_OBJECT_0);
    FILETIME birth{},end{},kernel{},user{};
    assert(GetProcessTimes(process.h,&birth,&end,&kernel,&user));
    Header h{64,child.dwProcessId,Number(birth),1,1000,100,10};
    Wire::SetText(h.product,"Lemmylevni");Wire::SetText(h.build,"retention-fixture");Wire::SetText(h.revision,"unknown");
    assert(QueryOwner(h.pid,h.birth)==Owner::Terminated);
    for(unsigned i=1;i<=257;++i){h.capture=i;MakeFile(dir,h);}
    h.pid=GetCurrentProcessId();assert(GetProcessTimes(GetCurrentProcess(),&birth,&end,&kernel,&user));
    h.birth=Number(birth);MakeFile(dir,h);auto live=dir/Name(h);
    ++h.birth;MakeFile(dir,h);auto reused=dir/Name(h);
    std::filesystem::path foreign=dir/L"Lemmylevni-foreign.lmvd";std::ofstream(foreign)<<"foreign";
    NativeFixture::damageDeletionCandidate=true;
    assert(!Retain(dir)); // At least one more entry exists beyond the proven subset.
    const auto count=[&]{return std::distance(std::filesystem::directory_iterator(dir),std::filesystem::directory_iterator());};
    assert(count()<40 && count()>=20 && !NativeFixture::damagedPath.empty());
    assert(!Retain(dir)); // PID-reused capture is intentionally unclassifiable.
    assert(count()==20 && std::filesystem::exists(live) && std::filesystem::exists(reused) &&
           std::filesystem::exists(foreign) && std::filesystem::exists(NativeFixture::damagedPath));
}
}
int main(int argc,char** argv){
    if(argc!=2)return 2;
    const std::string mode=argv[1];
    if(mode=="quit")return 0;
    if(mode=="retention"){RetentionCase();return 0;}
    if(mode=="kill"){
        InitializeNative();
        if(Availability()!=RecorderStatus::Ready)return 3;
        auto s=Begin(SiteId::BridgeBinding,EvidenceClass::ExternalSdk);
        if(!s.invocation)return 4;
        Wire::Finish(*view,s,Outcome::Returned,ResultDomain::Boolean,1,nullptr,Now(),[]() noexcept {
            std::wprintf(L"%ls\n",CapturePath());std::fflush(stdout);Sleep(INFINITE);
        });
        return 5;
    }
    if(mode=="init-fault"){
        assert(Adapter::Arm());
        auto storage=std::make_unique<Wire::Mapping>();
        assert(!InitializeView<RaiseDuringInit>(storage.get(),Header{}) && Availability()==RecorderStatus::MappingFault);
        return 0;
    }
    if(mode=="guard-fault"){
        InitializeNative();assert(Availability()==RecorderStatus::Ready);
        Adapter::Call c{}; c.action=Adapter::Action::Snapshot;
        NativeFixture::faultAddress=reinterpret_cast<ULONG_PTR>(view)+sizeof(Wire::Mapping);
        assert(OutsidePropagates(c) && Availability()==RecorderStatus::Ready);
        NativeFixture::faultAddress=reinterpret_cast<ULONG_PTR>(view)+4;
        SetLastError(991);Dispatch(c);
        assert(!c.copied && Availability()==RecorderStatus::MappingFault && GetLastError()==991);
        assert(!Begin(SiteId::BridgeBinding,EvidenceClass::Ipc).invocation);
        return 0;
    }
    if(mode=="denied"){
        auto f=CreateFileW(L"Tani\\access-probe",GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
        assert(f==INVALID_HANDLE_VALUE && GetLastError()==ERROR_ACCESS_DENIED);
        InitializeNative();assert(Availability()==RecorderStatus::Unavailable && !CapturePath()[0]);
        return 0;
    }
    if(mode=="section-failure"){
        NativeFixture::restrictSection=true; SetLastError(991);InitializeNative();
        assert(NativeFixture::deniedSections==2 && Availability()==RecorderStatus::Unavailable &&
               RetentionIncomplete() && !CapturePath()[0] && GetLastError()==991);
        return 0;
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
