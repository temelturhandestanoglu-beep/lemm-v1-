// Real Windows overlapped I/O and recording failures. No graphics driver needed here.
#include "../../tools/latency/Host.cpp"
#include "../../OptiScaler/latency/Trace.h"
#include <cassert>

void testRetiredReads()
{
    using namespace dx9wire;
    wchar_t name[100];
    swprintf_s(name, L"\\\\.\\pipe\\latency-fault-%lu", GetCurrentProcessId());
    DWORD initial = 0, end = 0;
    assert(GetProcessHandleCount(GetCurrentProcess(), &initial));
    for (unsigned i=0; i<256; ++i)
    {
        Handle server(CreateNamedPipeW(name,PIPE_ACCESS_DUPLEX|FILE_FLAG_OVERLAPPED,
            PIPE_TYPE_BYTE|PIPE_WAIT|PIPE_REJECT_REMOTE_CLIENTS,1,4096,4096,1000,nullptr));
        Handle event(CreateEventW(nullptr,TRUE,FALSE,nullptr));
        assert(server && event);
        OVERLAPPED ov {};
        ov.hEvent = event.value;
        assert(!ConnectNamedPipe(server.value,&ov) && GetLastError()==ERROR_IO_PENDING);
        Handle client(CreateFileW(name,GENERIC_READ|GENERIC_WRITE,0,nullptr,OPEN_EXISTING,FILE_FLAG_OVERLAPPED,nullptr));
        assert(client && WaitForSingleObject(event.value,1000)==WAIT_OBJECT_0);
        Handle peer(CreateEventW(nullptr,TRUE,i%2!=0,nullptr));
        Ack a {};
        assert(!Collect(server.value,peer.value,Kind::Frame,a,i%2?5000:1));
        const DWORD e=GetLastError();
        assert(e==(i%2?ERROR_BROKEN_PIPE:ERROR_TIMEOUT));
        ResetEvent(peer.value);
        a.header.kind=Kind::Frame;
        a.header.bytes=sizeof(Ack)-sizeof(Header);
        a.frame=i+1;
        assert(Send(client.value,peer.value,&a,sizeof(a)));
        Ack recovered {};
        assert(Collect(server.value,peer.value,Kind::Frame,recovered,1000) && recovered.frame==i+1);
        client.reset();
        assert(!Collect(server.value,peer.value,Kind::Frame,a,1000));
    }
    assert(GetProcessHandleCount(GetCurrentProcess(),&end));
    printf("256 cancellations: 128 timeouts, 128 signalled peers, 256 successful retries, 256 disconnects, handles %lu -> %lu\n",initial,end);
    assert(end<=initial+2);
}

int main()
{
    using namespace latency;
    testRetiredReads();
    channel=connect(GetCurrentProcessId(),true);
    assert(channel && !channel->mode);
    assert(!LemmyLatencyV1(90,5,0));
    LemmyTrace::mode.store(5);
    Row r {};
    // Keep the producer ahead of the file writer. Full rings must drop instead of blocking.
    for (auto& x:r.stamp) x=1111111111111111111ULL;
    for (auto& x:r.data) x=2222222222222222222ULL;
    const auto t=GetTickCount64();
    unsigned batches=0;
    while (!read(channel->fault))
    {
        assert(GetTickCount64()-t<120000);
        for (int i=0;i<800;++i)
        {
            ++r.id;
            channel->proxy.put(r);
            channel->host.put(r);
        }
        ++batches;
        Sleep(15);
    }
    writer.join();
    assert(!LemmyTrace::recording() && !channel->mode && !channel->allowed);
    assert(read(channel->host.drops)>0 && read(channel->proxy.drops)>0);
    size_t count=0;
    for (auto& file:std::filesystem::directory_iterator("."))
    {
        if(file.path().extension()!=".csv") continue;
        auto size=file.file_size();
        printf("CSV limit stopped writer at %llu bytes, %u pressure batches, drops %ld/%ld, mode=%ld\n",
               size,batches,channel->proxy.drops,channel->host.drops,channel->mode);
        assert(size >= 128ULL*1024*1024 && size < 130ULL*1024*1024);
        ++count;
    }
    assert(count==1);
}
