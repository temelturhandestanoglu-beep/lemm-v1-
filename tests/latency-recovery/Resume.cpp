// The x86 sender uses a real overlapped pipe. Seed a known spare-time history,
// inject a capture delay and simulate foreground ownership on headless CI.
#include <windows.h>
#include <cassert>
#include <thread>
static bool inFocus = true;
static DWORD TestOwner(HWND, DWORD* pid)
{
    if (pid) *pid = inFocus ? GetCurrentProcessId() : 0;
    return GetCurrentThreadId();
}
#define GetWindowThreadProcessId TestOwner
#include "../../tools/latency/Proxy.cpp"
#undef GetWindowThreadProcessId
#undef Collect
#undef Post

int main()
{
    using namespace latency;
    const auto pid = GetCurrentProcessId();
    const auto proc = GetCurrentProcess();
    auto ch = connect(pid, true);
    assert(ch && !ch->mode);
    wchar_t name[96];
    swprintf_s(name,L"\\\\.\\pipe\\lemmy-resume-%lu",pid);
    Handle server(CreateNamedPipeW(name,PIPE_ACCESS_DUPLEX|FILE_FLAG_OVERLAPPED,
        PIPE_TYPE_BYTE|PIPE_WAIT|PIPE_REJECT_REMOTE_CLIENTS,1,4096,4096,1000,nullptr));
    Handle event(CreateEventW(nullptr,TRUE,FALSE,nullptr));
    assert(server && event);
    OVERLAPPED ov {};
    ov.hEvent=event.value;
    assert(!ConnectNamedPipe(server.value,&ov) && GetLastError()==ERROR_IO_PENDING);
    Handle client(CreateFileW(name,GENERIC_READ|GENERIC_WRITE,0,nullptr,OPEN_EXISTING,FILE_FLAG_OVERLAPPED,nullptr));
    assert(client && WaitForSingleObject(event.value,1000)==WAIT_OBJECT_0);
    channel = connect(pid,false);
    assert(channel);
    peerId=pid;
    frequency=freq();
    owner.store(GetCurrentThreadId());
    row.generation=1;
    int unexpected=0, stale=0, retained=0, normal=0, repeated=0;
    for (unsigned i=1; i<=1200; ++i)
    {
        const int choice=i%12;
        ch->mode=3; ch->allowed=1; ch->outputs=2;
        foreign.store(false);
        revision=ch->serial;
        gate.reset();
        for(int j=0;j<250;++j) gate.observe(true,2,33.,29.,0.);
        assert(gate.budget==.8);
        const unsigned pause=choice==1?1000:choice==2?35:choice==3?8:0;
        latency::start=tick()-frequency*pause/1000;
        dx9wire::Frame frame;
        frame.generation = row.generation + (choice==4);
        frame.id = row.id + 1 + (choice==5);
        if (choice==6) ++ch->serial;
        inFocus=choice!=7;
        assert(post(client.value,proc,Kind::Frame,&frame,sizeof(frame),choice!=8));
        if (pause && allowance>0) ++stale;
        if (choice==9) { std::thread other([]{latency::beforePoll(false);}); other.join(); }
        if (choice==10) ++ch->serial;
        const auto prior=ch->applied;
        beforePoll(choice==11);
        const auto once=ch->applied;
        beforePoll(false);
        if (ch->applied!=once) ++repeated;
        if (choice!=0 && once!=prior) ++unexpected;
        if (choice==0 && once!=prior) ++normal;
        if (!inFocus && row.stamp[3] && gate.budget>0) ++retained;

        Header h;
        dx9wire::Frame body;
        assert(Receive(server.value,proc,&h,sizeof(h)) && h.kind==Kind::Frame);
        assert(Receive(server.value,proc,&body,sizeof(body)) && body.id==frame.id);
        Ack a,received;
        a.frame=body.id; a.generation=body.generation;
        a.header.kind=Kind::Frame; a.header.bytes=sizeof(a)-sizeof(h);
        a.result=Result::Presented; a.state=StateFrameGen;
        assert(Send(server.value,proc,&a,sizeof(a)));
        assert(collect(client.value,proc,Kind::Frame,received,1000));
        Row saved;
        assert(ch->proxy.take(saved) && saved.id==frame.id && saved.data[3]);
    }
    printf("RESUME 1200 samples positive=%d unexpected=%d stale=%d background_retained=%d double=%d\n",
           normal,unexpected,stale,retained,repeated);
    return (!normal || unexpected || stale || retained || repeated) ? 1 : 0;
}
