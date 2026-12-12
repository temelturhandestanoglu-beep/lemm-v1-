// Exercise both adapters on a real overlapped pipe, without a game or a display.
#include <cassert>
#include <cstdlib>
#include <string>
#include <cstdio>
#ifdef _WIN64
#include "../../tools/latency/Host.cpp"
#include "../../OptiScaler/latency/Present.h"
#else
// This runner has no interactive desktop. Only the foreground-owner query is
// simulated on this test sender. IPC, input gate, QPC and the writer are real.
#include <windows.h>
static bool foreground = true;
static DWORD TestOwner(HWND,DWORD* pid)
{
    if(pid) *pid=foreground ? GetCurrentProcessId() : 0;
    return GetCurrentThreadId();
}
#define GetWindowThreadProcessId TestOwner
#include "../../tools/latency/Proxy.cpp"
#undef GetWindowThreadProcessId
#undef Collect
#undef Post
#endif

#include "Monitor.h"
#ifdef _WIN64
int main()
{
    using namespace latency;
    using namespace dx9wire;
    channel = connect(GetCurrentProcessId(), true);
    assert(channel && channel->mode == 0);
    assert(LemmyTrace::endpoint());
    assert(!LemmyTrace::recording());
    DXGI_SWAP_CHAIN_DESC desc{};
    desc.Windowed = TRUE;
    desc.Flags = DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
    assert(!LemmyTrace::requestVrr(1,0,false,true,false,desc));
    wchar_t name[100];
    swprintf_s(name, L"\\\\.\\pipe\\lemmy-timing-%lu", GetCurrentProcessId());
    HANDLE p = CreateNamedPipeW(name, PIPE_ACCESS_DUPLEX | FILE_FLAG_OVERLAPPED,
        PIPE_TYPE_BYTE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS,1,4096,4096,1000,nullptr);
    assert(p != INVALID_HANDLE_VALUE);
    OVERLAPPED ov{};
    ov.hEvent = CreateEventW(nullptr,TRUE,FALSE,nullptr);
    assert(!ConnectNamedPipe(p, &ov) && GetLastError()==ERROR_IO_PENDING);
    STARTUPINFOW si{sizeof(si)};
    PROCESS_INFORMATION proc{};
    std::wstring command = L"wire32.exe " + std::to_wstring(GetCurrentProcessId());
    assert(CreateProcessW(nullptr,command.data(),nullptr,nullptr,FALSE,0,nullptr,nullptr,&si,&proc));
    assert(WaitForSingleObject(ov.hEvent,10000)==WAIT_OBJECT_0);
    HANDLE timer=CreateWaitableTimerExW(nullptr,nullptr,CREATE_WAITABLE_TIMER_HIGH_RESOLUTION,TIMER_ALL_ACCESS);
    assert(timer);
    Monitor host,client;
    unsigned changes=0, spikes=0, i=0, strong=0;
    const unsigned modes[]={1,3,5,3,0,3,1,3};
    bool close=false;
    while (!close)
    {
        ++i;
        Header h;
        dx9wire::Frame f;
        assert(receive(p,proc.hProcess,&h,sizeof(h),INFINITE) && h.kind==Kind::Frame);
        assert(receive(p,proc.hProcess,&f,sizeof(f)) && f.id==i && f.generation==1+i/1741);
        if (i%600==1)
        {
            assert(LemmyLatencyV1(90,modes[(i/600)%8],0)==0);
            ++changes;
        }
        const int mult[]={2,3,4,6,8};
        const bool stall=i%977==0;
        if (stall) ++spikes;
        LemmyLatencyV1(18,i%1247!=0,1);
        LemmyLatencyV1(19,i-1,i%911==0?0:i-1);
        LemmyLatencyV1(20,i%2111!=0,1);
        LemmyLatencyV1(25,i,1);
        LemmyLatencyV1(29,i,mult[(i/1201)%5]);
        LemmyLatencyV1(24,0,0);
        LARGE_INTEGER due;
        due.QuadPart=-(stall?850000LL:((i/900)%2 ? 330000LL:85000LL));
        assert(SetWaitableTimer(timer,&due,0,nullptr,nullptr,FALSE));
        assert(WaitForSingleObject(timer,5000)==WAIT_OBJECT_0);
        close=GetTickCount64()-host.begin>=720000;
        host.sample(GetCurrentProcess(),i,"HOST",close);
        client.sample(proc.hProcess,i,"PROXY",close);
        Ack a;
        a.header.kind=Kind::Frame;
        a.header.bytes=sizeof(a)-sizeof(h);
        a.generation=f.generation;
        a.frame=i;
        a.result=Result::Presented;
        a.state=StateFrameGen | (i%1999==0?StateMenu:0);
        if (close) a.state|=0x80000000;
        assert(send(p,proc.hProcess,&a,sizeof(a)));
        if (read(channel->allowed)) ++strong;
        assert(!read(channel->fault));
    }
    assert(WaitForSingleObject(proc.hProcess,10000)==WAIT_OBJECT_0);
    DWORD code;
    assert(GetExitCodeProcess(proc.hProcess,&code) && !code);
    LemmyLatencyV1(90,0,0);
    stop.store(true);
    writer.join();
    CloseHandle(timer);
    printf("WIRE frames=%u mode_changes=%u stalls=%u host_eligible=%u actual_waits=%ld warnings=%ld drops=%ld/%ld\n",
        i,changes,spikes,strong,channel->applied,channel->jumps,channel->proxy.drops,channel->host.drops);
    assert(i>20000 && changes>25 && spikes>10 && strong>0 && !channel->fault);
    assert(!channel->mode && !channel->allowed && !channel->proxy.drops && !channel->host.drops);
}
#else
int main(int argc,char** argv)
{
    using namespace dx9wire;
    assert(argc==2);
    DWORD pid=std::strtoul(argv[1],nullptr,10);
    auto name=L"\\\\.\\pipe\\lemmy-timing-"+std::to_wstring(pid);
    HANDLE p=CreateFileW(name.c_str(),GENERIC_READ|GENERIC_WRITE,0,nullptr,OPEN_EXISTING,FILE_FLAG_OVERLAPPED,nullptr);
    HANDLE peer=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION|SYNCHRONIZE,FALSE,pid);
    assert(peer && p!=INVALID_HANDLE_VALUE);
    for(unsigned i=1;i<=1000000;++i)
    {
        dx9wire::Frame f;
        f.generation=1+i/1741;
        f.id=i;
        f.syncInterval=1;
        foreground = i%1601>=12;
        if (i%1009==0) Sleep(12);
        assert(latency::post(p,peer,Kind::Frame,&f,sizeof(f),i%1777!=0));
        latency::beforePoll(i%1999==0);
        latency::beforePoll(false);
        Ack a;
        assert(latency::collect(p,peer,Kind::Frame,a,5000));
        assert(a.frame==i && a.generation==f.generation);
        if (a.state & 0x80000000) return 0;
    }
}
#endif
