#include "OptiScaler/diagnostics/FaultEvidence.h"
#include <cstdio>
#include <new>
#include <fstream>
#include <sstream>
#include <string>
#if defined(_WIN32)
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/mman.h>
#include <unistd.h>
#endif
using namespace Lemmylevni::Diagnostics::FaultEvidence;
int main(int argc,char** argv){
    if(argc!=2) return 2;
#if defined(_WIN32)
    auto file=CreateFileA(argv[1],GENERIC_READ|GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,0,nullptr);
    if(file==INVALID_HANDLE_VALUE)return 3;
    auto map=CreateFileMappingW(file,nullptr,PAGE_READWRITE,0,sizeof(Wire::Mapping),nullptr);
    auto* address=MapViewOfFile(map,FILE_MAP_WRITE,0,0,0); if(!address)return 4;
#else
    int fd=open(argv[1],O_RDWR|O_CREAT|O_EXCL,0600);if(fd<0||ftruncate(fd,sizeof(Wire::Mapping)))return 3;
    auto* address=mmap(nullptr,sizeof(Wire::Mapping),PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);if(address==MAP_FAILED)return 4;
#endif
    auto& m=*new(address) Wire::Mapping{}; Header h{};
#if defined(_WIN32)
    FILETIME start{},exit{},kernel{},user{};if(!GetProcessTimes(GetCurrentProcess(),&start,&exit,&kernel,&user))return 4;
    h.pid=GetCurrentProcessId();h.birth=(uint64_t(start.dwHighDateTime)<<32)|start.dwLowDateTime;
#else
    h.pid=getpid();
    std::ifstream stat("/proc/self/stat");std::string line;std::getline(stat,line);
    if(line.rfind(')')==std::string::npos)return 4;
    std::istringstream row(line.substr(line.rfind(')')+1));std::string token;
    for(unsigned field=3;field<=22;++field)if(!(row>>token))return 4;
    const auto ticks=std::stoull(token);
    std::ifstream system("/proc/stat");uint64_t boot=0;
    while(std::getline(system,line))if(line.starts_with("btime ")){boot=std::stoull(line.substr(6));break;}
    if(!boot)return 4;
    h.birth=(boot+11644473600ull)*10000000ull+ticks*10000000ull/sysconf(_SC_CLK_TCK);
#endif
    h.capture=73; h.frequency=1000; h.qpc=100; h.utc=20; h.arch=64;
    Wire::SetText(h.product,"Lemmylevni"); Wire::SetText(h.build,"test"); Wire::SetText(h.revision,"unknown"); Wire::Initialize(m,h);
    Correlation c{}; c.valid=Correlation::Session|Correlation::Generation|Correlation::Frame; c.session=7; c.generation=8;c.frame=9;
    Details d{}; d.valid=Details::Expected; d.expected=77;
    auto s=Wire::Start(m,SiteId::BridgeBinding,EvidenceClass::ExternalSdk,c,d,1,101,0);
    // Kill after a real inactive bank starts changing and before its commit.
    auto& slot=m.live[s.slot]; if(!Wire::Claim(slot,s.invocation))return 5;
    SlotView prior{}; if(!Wire::Read(slot,prior))return 6;
    auto update=prior.record;update.outcome=Outcome::Failed;update.domain=ResultDomain::HResult;update.raw=0x80004005;update.returned=110;
    Wire::Publish(slot,update,[]() noexcept {
        std::puts("READY");std::fflush(stdout);
#if defined(_WIN32)
    Sleep(INFINITE);
#else
    for(;;)pause();
#endif
    });
}
