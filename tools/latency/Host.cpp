#include "Channel.h"
#include <d3d11.h>
#include <dxgi1_6.h>
#include <psapi.h>
#include <tlhelp32.h>
#include <wrl/client.h>
#include <filesystem>
#include <thread>
#include <atomic>

namespace latency
{
inline thread_local Row current{};
inline thread_local bool live;
inline thread_local dx9wire::Kind incoming{};
inline thread_local unsigned transport;
inline std::atomic<bool> stop{false};
inline std::thread writer;
inline void fail()
{
    InterlockedExchange(&channel->fault, 1);
    InterlockedExchange(&channel->mode, 0);
    InterlockedExchange(&channel->allowed, 0);
}
void writeRows() noexcept
{
    wchar_t fileName[128];
    swprintf_s(fileName,L"XeFG-%lu-%llu.csv", GetCurrentProcessId(), tick());
    FILE* fp = nullptr;
    if (_wfopen_s(&fp,fileName,L"wbx") || !fp) { fail(); return; }
    char cache[65536];
    setvbuf(fp,cache,_IOFBF,sizeof(cache));
    const auto hz = freq();
    fprintf(fp,"side,hz,generation,id");
    for(int i=0;i<32;i++) fprintf(fp,",t%d",i);
    for(int i=0;i<20;i++) fprintf(fp,",v%d",i);
    fprintf(fp,",drops\n");
    for (;;)
    {
        bool done = stop.load();
        for(int side=0;side<2;side++)
        {
            auto& ring = side ? channel->host : channel->proxy;
            Row r{};
            for(int n=0;n<512 && ring.take(r);n++)
            {
                fprintf(fp,"%s,%llu,%llu,%llu",side?"host":"proxy",hz,r.generation,r.id);
                for(auto v:r.stamp) fprintf(fp,",%llu",v);
                for(auto v:r.data) fprintf(fp,",%llu",v);
                fprintf(fp,",%ld\n",read(ring.drops));
            }
        }
        if (fflush(fp) || ferror(fp) || _ftelli64(fp) >= 128LL*1024*1024) { fail(); break; }
        if (done) break;
        Sleep(80);
    }
    fclose(fp);
}
bool receive(HANDLE p,HANDLE g,void* dst,uint32_t n,DWORD timeout=dx9wire::IpcTimeoutMs)
{
    bool ok=dx9wire::Receive(p,g,dst,n,timeout);
    if (!ok || !channel) return ok;
    if (timeout==INFINITE && n==sizeof(dx9wire::Header))
    {
        incoming=static_cast<dx9wire::Header*>(dst)->kind;
        return ok;
    }
    if (incoming==dx9wire::Kind::Build && n==sizeof(dx9wire::Build))
        transport=unsigned(static_cast<dx9wire::Build*>(dst)->transport);
    if (incoming==dx9wire::Kind::Frame && n==sizeof(dx9wire::Frame))
    {
        auto& f=*static_cast<dx9wire::Frame*>(dst);
        const LONG m=read(channel->mode);
        live=m!=0;
        if (live)
        {
            current={};
            current.generation=f.generation;
            current.id=f.id;
            current.stamp[0]=tick();
            current.data[0]=m;
            current.data[1]=transport;
            current.data[2]=f.syncInterval;
            current.data[15]=read(channel->serial);
        }
    }
    return ok;
}
bool send(HANDLE p,HANDLE g,const dx9wire::Ack* a,uint32_t n)
{
    if (channel && live && a->header.kind==dx9wire::Kind::Frame)
    {
        auto& r=current;
        r.stamp[1]=tick();
        r.data[3]=a->state;
        r.data[4]=unsigned(a->result);
        bool allow = r.data[0]==3 && r.data[15]==U(read(channel->serial)) &&
            !r.data[18] && r.stamp[18] && (r.data[6] & 1) && r.data[7] && r.data[10] &&
            r.data[14]>=2 && r.data[14]<=8 && r.stamp[24] && r.stamp[29] &&
            a->result==dx9wire::Result::Presented && !(a->state & dx9wire::StateMenu);
        InterlockedExchange(&channel->outputs,LONG(r.data[14]));
        InterlockedExchange(&channel->allowed,allow);
        InterlockedExchange(&channel->vrr,r.stamp[27]!=0 && !r.data[19] && read(channel->mode)==5);
        live=false;
        bool ok=dx9wire::Send(p,g,a,n);
        r.stamp[2]=tick();
        channel->host.put(r);
        return ok;
    }
    return dx9wire::Send(p,g,a,n);
}
}

extern "C" __declspec(dllexport) unsigned __cdecl LemmyLatencyV1(unsigned id, unsigned long long a, unsigned long long b)
{
    using namespace latency;
    if (!channel) return 1;
    if (id==90)
    {
        if (a && !writer.joinable())
        {
            try { writer=std::thread(writeRows); } catch (...) { fail(); return 1; }
        }
        InterlockedIncrement(&channel->serial);
        InterlockedExchange(&channel->allowed,0);
        InterlockedExchange(&channel->delay,0);
        InterlockedExchange(&channel->depth,0);
        InterlockedExchange(&channel->vrr,0);
        if (!a || a==5) InterlockedExchange(&channel->rejected,0);
        InterlockedExchange(&channel->mode,LONG(a));
        if (read(channel->fault)) { fail(); return 1; }
        return 0;
    }
    if (id==91) return read(channel->delay);
    if (id==92) return read(channel->outputs);
    if (id==93) return read(channel->proxy.drops)+read(channel->host.drops);
    if (id==94) return read(channel->vrr);
    if (id==95) return read(channel->fault);
    if (id==96) return read(channel->depth);
    if (id==97) return read(channel->jumps);
    if (id==98) return read(channel->applied);
    if (id==99) return read(channel->rejected);
    if (!live || id>=32) return 0;
    auto& r=current;
    r.stamp[id]=tick();
    switch(id)
    {
        case 17: r.data[5]=a; break;
        case 18: r.data[6]=a+2*b; break;
        case 20: r.data[7]=a && b; break;
        case 19:
            r.data[8]=a;
            r.data[9]=b;
            // Values were captured immediately before StartNewFrame increments the count.
            if (!b || a+1-b>2)
            {
                r.data[18]=1;
                InterlockedIncrement(&channel->jumps);
            }
            break;
        case 25: r.data[10]=b; break;
        case 26: r.data[11]=(a<<32)|b; break;
        case 28: r.data[12]=(a<<32)|b; break;
        case 29: r.data[13]=a; r.data[14]=b; break;
        case 30:
            r.data[16]=a;
            r.data[17]=b;
            InterlockedExchange(&channel->depth, b && a>=b && a-b<256 ? LONG(a-b+1) : 0);
            break;
        case 31:
            r.data[19]=a;
            InterlockedExchange(&channel->rejected,1);
            break;
    }
    return 0;
}

#define wmain OriginalHost
#define Receive(...) latency::receive(__VA_ARGS__)
#define Send(...) latency::send(__VA_ARGS__)
#include "../dx9-x86/host.cpp"
#undef Send
#undef Receive
#undef wmain
int wmain(int argc,wchar_t** argv)
{
    latency::channel=latency::connect(GetCurrentProcessId(),true);
    int code=OriginalHost(argc,argv);
    latency::stop.store(true);
    if (latency::writer.joinable()) latency::writer.join();
    return code;
}
