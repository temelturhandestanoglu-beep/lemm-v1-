// Exercise both adapters on a real overlapped pipe, without a game or a display.
#include <cassert>
#include <cstdlib>
#include <string>
#include <cstdio>
#ifdef _WIN64
#include "Host.cpp"
#else
#include "Proxy.cpp"
#undef Collect
#undef Post
#endif

#ifdef _WIN64
int main()
{
    using namespace latency;
    using namespace dx9wire;
    channel = connect(GetCurrentProcessId(), true);
    assert(channel && channel->mode == 0);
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
    std::wstring command = L"exports\\wire32.exe " + std::to_wstring(GetCurrentProcessId());
    assert(CreateProcessW(nullptr,command.data(),nullptr,nullptr,FALSE,0,nullptr,nullptr,&si,&proc));
    assert(WaitForSingleObject(ov.hEvent,10000)==WAIT_OBJECT_0);
    for(unsigned i=1;i<=400;++i)
    {
        Header h;
        dx9wire::Frame f;
        assert(receive(p,proc.hProcess,&h,sizeof(h),INFINITE) && h.kind==Kind::Frame);
        assert(receive(p,proc.hProcess,&f,sizeof(f)) && f.id==i && f.generation==7);
        if (i==1)
        {
            assert(!live && !writer.joinable());
            LemmyLatencyV1(90,3,0);
        }
        if (i>1) assert(live);
        LemmyLatencyV1(18,1,1);
        LemmyLatencyV1(20,1,1);
        LemmyLatencyV1(25,i,1);
        LemmyLatencyV1(29,i,2);
        LemmyLatencyV1(24,0,0);
        Ack a;
        a.header.kind=Kind::Frame;
        a.header.bytes=sizeof(a)-sizeof(h);
        a.generation=7;
        a.frame=i;
        a.result=Result::Presented;
        a.state=StateFrameGen;
        assert(send(p,proc.hProcess,&a,sizeof(a)));
    }
    assert(WaitForSingleObject(proc.hProcess,10000)==WAIT_OBJECT_0);
    DWORD code;
    assert(GetExitCodeProcess(proc.hProcess,&code) && !code);
    LemmyLatencyV1(90,0,0);
    stop.store(true);
    writer.join();
    assert(!channel->mode && !channel->allowed && !channel->fault && !channel->proxy.drops && !channel->host.drops);
    puts("400 cross-process messages and shutdown passed");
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
    for(unsigned i=1;i<=400;++i)
    {
        dx9wire::Frame f;
        f.generation=7;
        f.id=i;
        f.syncInterval=1;
        assert(latency::post(p,peer,Kind::Frame,&f,sizeof(f),true));
        latency::beforePoll(false);
        Ack a;
        assert(latency::collect(p,peer,Kind::Frame,a,5000));
        assert(a.frame==i && a.generation==7);
    }
}
#endif
