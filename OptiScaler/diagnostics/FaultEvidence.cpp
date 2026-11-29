#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include "FaultEvidence.h"
#include "FaultEvidenceRetention.h"
#include "../BuildInfo.h"
#include <algorithm>
#include <cwchar>
#include <filesystem>
#include <new>
#include <memory>
#include <string>
#include <vector>

extern "C" IMAGE_DOS_HEADER __ImageBase;
namespace Lemmylevni::Diagnostics::FaultEvidence
{
namespace
{
namespace fs=std::filesystem;
struct LastErrorGuard { DWORD saved=GetLastError(); ~LastErrorGuard(){SetLastError(saved);} };
struct Handle {
    HANDLE h=INVALID_HANDLE_VALUE;
    explicit Handle(HANDLE value):h(value){}
    Handle(const Handle&)=delete;
    ~Handle(){if(h && h!=INVALID_HANDLE_VALUE)CloseHandle(h);}
};
Wire::Mapping* view=nullptr;
wchar_t capturePath[32768]{};
uint64_t Number(FILETIME t) noexcept {return (uint64_t(t.dwHighDateTime)<<32)|t.dwLowDateTime;}
uint64_t Now() noexcept {
    LARGE_INTEGER value{};
    return QueryPerformanceCounter(&value)?uint64_t(value.QuadPart):0;
}
int Filter(EXCEPTION_POINTERS* e,const void* base) noexcept {
    if(!e || !e->ExceptionRecord) return EXCEPTION_CONTINUE_SEARCH;
    const auto* r=e->ExceptionRecord;
    if(r->ExceptionCode!=EXCEPTION_IN_PAGE_ERROR || r->NumberParameters<3) return EXCEPTION_CONTINUE_SEARCH;
    const auto address=r->ExceptionInformation[1];
    const auto start=reinterpret_cast<uintptr_t>(base);
    return Adapter::InPageAddress(r->ExceptionCode,r->NumberParameters,address,start)?EXCEPTION_EXECUTE_HANDLER:EXCEPTION_CONTINUE_SEARCH;
}
void InPageFault() noexcept {
    // Never touch a failed view here. Stop wins even over an in-flight fault.
    auto prior=RecorderStatus::Ready;
    if(!Adapter::status.compare_exchange_strong(prior,RecorderStatus::MappingFault)){
        prior=RecorderStatus::Initializing;
        Adapter::status.compare_exchange_strong(prior,RecorderStatus::MappingFault);
    }
}
void Execute(Adapter::Call& call) noexcept {
    Adapter::RecordCall(*view,call,GetCurrentThreadId(),Now());
}
// SEH leaves contain no C++ owners or application calls. Unrelated faults propagate.
void Guarded(Adapter::Call& call) noexcept {
    __try { if(Availability()==RecorderStatus::Ready) Execute(call); }
    __except(Filter(GetExceptionInformation(),view)){InPageFault();}
}
int CountExceptions() noexcept {
    LastErrorGuard preserve;
    return std::uncaught_exceptions();
}
void Dispatch(Adapter::Call& call) noexcept {
    LastErrorGuard preserve;
    Guarded(call);
}
void Construct(Wire::Mapping* address,const Header& header) noexcept {
    ::new(address) Wire::Mapping{};
    Wire::Initialize(*address,header);
}
template<auto construct=Construct>
bool InitializeView(Wire::Mapping* address,const Header& header) noexcept {
    __try { construct(address,header); return true; }
    __except(Filter(GetExceptionInformation(),address)){InPageFault(); return false;}
}
std::wstring Name(const Header& h){
    return L"Lemmylevni-"+std::to_wstring(h.pid)+L"-"+std::to_wstring(h.birth)+L"-"+std::to_wstring(h.capture)+L".lmvd";
}
enum class Owner { Terminated,Live,Unknown };
Owner QueryOwner(uint32_t pid,uint64_t birth) noexcept {
    Handle p(OpenProcess(SYNCHRONIZE|PROCESS_QUERY_LIMITED_INFORMATION,FALSE,pid));
    if(!p.h) return GetLastError()==ERROR_INVALID_PARAMETER?Owner::Terminated:Owner::Unknown;
    FILETIME created{},exit{},kernel{},user{};
    if(!GetProcessTimes(p.h,&created,&exit,&kernel,&user) || Number(created)!=birth) return Owner::Unknown;
    switch(WaitForSingleObject(p.h,0)){
    case WAIT_OBJECT_0: return Owner::Terminated;
    case WAIT_TIMEOUT: return Owner::Live;
    default: return Owner::Unknown;
    }
}
bool Regular(HANDLE handle) noexcept {
    BY_HANDLE_FILE_INFORMATION info{};
    return GetFileInformationByHandle(handle,&info) && info.nNumberOfLinks==1 &&
           !(info.dwFileAttributes&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY));
}
bool Own(HANDLE handle,const fs::path& name,Header& h){
    LARGE_INTEGER size{};
    if(!Regular(handle) || !GetFileSizeEx(handle,&size) || size.QuadPart!=sizeof(Wire::Mapping)) return false;
    std::array<uint32_t,1+Wire::HeaderWords> words{};
    DWORD count=0;
    if(!ReadFile(handle,words.data(),sizeof(words),&count,nullptr) || count!=sizeof(words) || words[0]!=Wire::Magic) return false;
    Wire::Metadata meta{};
    std::copy_n(words.begin()+1,meta.size(),meta.begin());
    if(!Wire::ValidHeader(meta)) return false;
    h=Wire::DecodeHeader(meta);
    return Name(h)==name;
}
bool ValidBody(HANDLE file,const Header& header){
    constexpr size_t count=sizeof(Wire::Mapping)/sizeof(uint32_t);
    auto words=std::make_unique<uint32_t[]>(count);
    LARGE_INTEGER start{};
    DWORD read=0;
    return SetFilePointerEx(file,start,nullptr,FILE_BEGIN) &&
        ReadFile(file,words.get(),sizeof(Wire::Mapping),&read,nullptr) &&
        read==sizeof(Wire::Mapping) && Wire::ValidDiskSlots(words.get(),count,Wire::EncodeHeader(header).back());
}
struct Candidate { fs::path name; uint64_t birth{},capture{}; };
bool Retain(const fs::path& directory){
    WIN32_FIND_DATAW entry{};
    auto finder=FindFirstFileW((directory/L"Lemmylevni-*.lmvd").c_str(),&entry);
    if(finder==INVALID_HANDLE_VALUE) return GetLastError()==ERROR_FILE_NOT_FOUND;
    struct FindGuard { HANDLE h; ~FindGuard(){FindClose(h);} } close{finder};
    const auto inspect=[&](Candidate& candidate){
        using enum Maintenance::Eligibility;
        if(entry.dwFileAttributes&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT)) return Keep;
        const fs::path name(entry.cFileName);
        Handle f(CreateFileW((directory/name).c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,
                             nullptr,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,nullptr));
        if(f.h==INVALID_HANDLE_VALUE) return Unknown;
        Header h{};
        if(!Own(f.h,name,h)) return Keep;
        switch(QueryOwner(h.pid,h.birth)){
        case Owner::Live: return Keep;
        case Owner::Unknown: return Unknown;
        case Owner::Terminated:
            if(!ValidBody(f.h,h)) return Unknown;
            candidate={name,h.birth,h.capture};
            return Terminated;
        }
        return Unknown;
    };
    const auto next=[&]{
        if(FindNextFileW(finder,&entry)) return Maintenance::Advance::More;
        return GetLastError()==ERROR_NO_MORE_FILES?Maintenance::Advance::End:Maintenance::Advance::Error;
    };
    const auto remove=[&](const Candidate& item){
        // Revalidate the same handle that is subsequently marked for deletion.
        Handle f(CreateFileW((directory/item.name).c_str(),GENERIC_READ|DELETE,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,nullptr));
        Header h{};
        FILE_DISPOSITION_INFO disposition{TRUE};
        return f.h!=INVALID_HANDLE_VALUE && Own(f.h,item.name,h) && h.birth==item.birth && h.capture==item.capture &&
               QueryOwner(h.pid,h.birth)==Owner::Terminated && ValidBody(f.h,h) &&
               SetFileInformationByHandle(f.h,FileDispositionInfo,&disposition,sizeof(disposition));
    };
    return Maintenance::RetainRecent<Candidate>(inspect,next,remove);
}
bool CreateCapture(const fs::path& directory,const Header& h){
    if(!CreateDirectoryW(directory.c_str(),nullptr) && GetLastError()!=ERROR_ALREADY_EXISTS) return false;
    const auto attrs=GetFileAttributesW(directory.c_str());
    if(attrs==INVALID_FILE_ATTRIBUTES || !(attrs&FILE_ATTRIBUTE_DIRECTORY) || (attrs&FILE_ATTRIBUTE_REPARSE_POINT)) return false;
    // Pin the actual directory across enumeration, cleanup and creation (no delete or write sharing).
    Handle pin(CreateFileW(directory.c_str(),FILE_READ_ATTRIBUTES,FILE_SHARE_READ,nullptr,OPEN_EXISTING,
                          FILE_FLAG_OPEN_REPARSE_POINT|FILE_FLAG_BACKUP_SEMANTICS,nullptr));
    BY_HANDLE_FILE_INFORMATION dirInfo{};
    if(pin.h==INVALID_HANDLE_VALUE || !GetFileInformationByHandle(pin.h,&dirInfo) ||
       !(dirInfo.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY) || (dirInfo.dwFileAttributes&FILE_ATTRIBUTE_REPARSE_POINT)) return false;
    if(!Retain(directory)) Adapter::retentionIncomplete.store(true);
    auto path=directory/Name(h);
    if(path.native().size()>=std::size(capturePath)) return false;
    Handle file(CreateFileW(path.c_str(),GENERIC_READ|GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr));
    if(file.h==INVALID_HANDLE_VALUE) return false;
    // If storage setup fails after CREATE_NEW, never delete by a re-resolved pathname.
    // Its unpublished header is unclassifiable and must not be included in retention.
    struct NewFile {
        bool ready=false;
        ~NewFile(){if(!ready) Adapter::retentionIncomplete.store(true);}
    } created;
    Handle section(CreateFileMappingW(file.h,nullptr,PAGE_READWRITE,0,sizeof(Wire::Mapping),nullptr));
    if(!section.h) return false;
    auto* address=static_cast<Wire::Mapping*>(MapViewOfFile(section.h,FILE_MAP_READ|FILE_MAP_WRITE,0,0,sizeof(Wire::Mapping)));
    if(!address) return false;
    if(!InitializeView(address,h)) return false;
    created.ready=true;
    view=address; // Process-owned view. The OS keeps its section alive after both handles close.
    std::copy(path.native().begin(),path.native().end(),capturePath);
    Adapter::path.store(capturePath,std::memory_order_release);
    return true;
}
void NativeInit(){
    Header h{}; h.arch=sizeof(void*)*8; h.pid=GetCurrentProcessId();
    FILETIME birth{},exit{},kernel{},user{},utc{};
    LARGE_INTEGER frequency{};
    if(!GetProcessTimes(GetCurrentProcess(),&birth,&exit,&kernel,&user) || !QueryPerformanceFrequency(&frequency)) return;
    h.birth=Number(birth); h.frequency=frequency.QuadPart;
    GetSystemTimeAsFileTime(&utc); h.utc=Number(utc); h.qpc=Now(); h.capture=h.qpc;
    if(!h.birth || !h.frequency || !h.capture || !h.utc) return;
    Wire::SetText(h.product,"Lemmylevni"); Wire::SetText(h.build,BuildInfo::ProductVersion()); Wire::SetText(h.revision,BuildInfo::SourceRevision());
    wchar_t buffer[32768]{};
    bool ok=Adapter::TryDirectories([&]{
        DWORD n=GetModuleFileNameW(reinterpret_cast<HMODULE>(&__ImageBase),buffer,DWORD(std::size(buffer)));
        return n && n<std::size(buffer) && CreateCapture(fs::path(buffer).parent_path()/L"Tani",h);
    },[&]{
        DWORD n=GetTempPathW(DWORD(std::size(buffer)),buffer);
        return n && n<std::size(buffer) && CreateCapture(fs::path(buffer)/L"Lemmylevni-Tani",h);
    });
    if(ok) Adapter::Ready(Dispatch,CountExceptions);
}
} // namespace
void InitializeNative() noexcept {
    LastErrorGuard preserve;
    if(!Adapter::Arm()) return;
    try {NativeInit();} catch(const std::exception&) {} // Only filesystem/string allocation in this staging function.
    auto prior=RecorderStatus::Initializing;
    Adapter::status.compare_exchange_strong(prior,RecorderStatus::Unavailable);
}
} // namespace Lemmylevni::Diagnostics::FaultEvidence
