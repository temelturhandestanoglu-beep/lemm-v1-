// Research only. Compare identical DXIL, roots, draws and fixed states.
// Nothing here wraps a game command list or returns an ID3D12PipelineState
// from a generic program.
#include <windows.h>
#include <initguid.h> // Define the SDK 621 database factory CLSID in this TU.
#include "index_checks.h"
#include <chrono>
#include <string_view>

extern "C" {
    __declspec(dllexport) extern const UINT D3D12SDKVersion = D3D12_SDK_VERSION;
    __declspec(dllexport) extern const char* D3D12SDKPath = ".\\D3D12\\";
}
static_assert(D3D12_SDK_VERSION==621);

namespace pgp {
using Clock=std::chrono::steady_clock;
using ns=std::chrono::nanoseconds;

// The optional prefilter can prove a miss but cannot authorize a hit.
// Retain exact canonical comparison for every possible match.
struct Staged {
    std::map<Buffer,Program> cache;
    struct Hint {
        D3D12_FILL_MODE fill;
        D3D12_BLEND source;
        UINT8 mask;
        bool operator==(const Hint&) const = default;
    };
    std::array<Hint,4> hints{};
    unsigned hits=0,compared=0;
    bool filtered=false;
    static Hint hint(const Graphics& g) {
        const auto& rt=g.BlendState.RenderTarget[0];
        return {g.RasterizerState.FillMode,rt.SrcBlend,rt.RenderTargetWriteMask};
    }
    bool possible(const Graphics& g) const {
        return std::find(hints.begin(),hints.end(),hint(g))!=hints.end();
    }
    static Buffer key(const Scene& s, const Graphics& g) {
        require(g.pRootSignature==s.root.Get() && !g.CachedPSO.CachedBlobSizeInBytes &&
                !g.StreamOutput.NumEntries && !g.StreamOutput.NumStrides,"profile scope");
        asd_gc::Encoder encoder;
        encoder.encode(g,s.signature);
        return std::move(encoder.db.data);
    }
    void prepare(Scene& s,bool useFilter) {
        filtered=useFilter;
        for (UINT i=0;i<4;i++) {
            const auto& g=s.states[i];
            if (filtered) hints[i]=hint(g);
            auto [it,added]=cache.try_emplace(key(s,g));
            require(added,"duplicate startup PSO");
            it->second.classic(s,g);
        }
    }
    void get(Scene& s,UINT i,Program& result) {
        const auto& g=s.states[i];
        auto existing=cache.end();
        if (!filtered || possible(g)) {
            ++compared;
            existing=cache.find(key(s,g));
        }
        if (existing==cache.end()) result.classic(s,g);
        else {
            result.legacy=existing->second.legacy;
            ++hits;
        }
    }
};

void verify(Scene& s) {
    std::array<Buffer,64> gold;
    std::set<Buffer> distinct;
    const auto original=load_shader_blob("sm5.rgba");
    require(original.size()==7*dc_draw::Bytes,"reference size");
    unsigned sm5diff=0;
    for (UINT i=0;i<64;i++) {
        if (i<7) std::printf("PGP_CHECK base=%u\n",i);
        Program p;
        p.classic(s,s.states[i]);
        gold[i]=p.draw(s,Scene::index(i));
        if (i<7) {
            distinct.insert(gold[i]);
            const auto* pixels=original.data()+i*dc_draw::Bytes;
            for (unsigned j=0;j<dc_draw::Bytes;j+=4)
                sm5diff+=std::memcmp(pixels+j,&gold[i][j],4)!=0;
        }
    }
    require(distinct.size()==7,"base images not distinct");
    std::printf("PGP_PORT sm5_sm6_different_pixels=%u total=28672 distinct=7\n",sm5diff);
    index_checks(s,gold);
    for (bool filtered:{false,true}) {
        Staged staged;
        staged.prepare(s,filtered);
        for (UINT i=64;i-- > 0;) {
            Program out;
            staged.get(s,i,out);
            require(out.draw(s,Scene::index(i))==gold[i],"staged mismatch");
        }
        require(staged.hits==4 && staged.compared==(filtered?4u:64u),"lookup count");
        if (filtered) {
            auto different=s.states[2];
            different.DepthStencilState.DepthFunc=D3D12_COMPARISON_FUNC_GREATER;
            require(staged.possible(different) &&
                    !staged.cache.contains(Staged::key(s,different)),"depth collision");
            different=s.states[2];
            different.VS=s.states[3].VS;
            require(staged.possible(different) &&
                    !staged.cache.contains(Staged::key(s,different)),"shader collision");
        }
        std::printf("PGP_STAGED filtered=%u states=64 early_hits=4 cold=60 compared=%u "
                    "equal=262144 different=0\n",UINT(filtered),staged.compared);
    }
    for (bool partial:{false,true}) {
        std::printf("PGP_CHECK partial=%u\n",unsigned(partial));
        Object collection;
        if (partial) collection=prepare(s);
        std::array<Program,64> programs;
        UINT wrong=0,links=0;
        for (UINT i=0;i<64;i++) {
            if (partial) links+=programs[i].adaptive(s,i,collection.Get());
            else programs[i].link(s,i,nullptr);
            auto actual=programs[i].draw(s,Scene::index(i));
            if (gold[i]!=actual) {
                UINT different=0,first=dc_draw::Bytes;
                for (UINT j=0;j<actual.size();j+=4) if (std::memcmp(&actual[j],&gold[i][j],4)) {
                    ++different;
                    first=std::min(first,j);
                }
                if (wrong<8) {
                    UINT a=0,v=0;
                    std::memcpy(&a,actual.data()+first,4);
                    std::memcpy(&v,gold[i].data()+first,4);
                    std::printf("PGP_MISMATCH partial=%u index=%u wrong=%u pixel=%u actual=%08x expected=%08x\n",
                                UINT(partial),i,different,first/4,a,v);
                }
                ++wrong;
            }
        }
        if(partial) {
            require(links==63 && programs[0].legacy.Get(),"line fallback");
            std::puts("PGP_ROUTE triangles=63 classic_line=1 repeat_triangles=6 repeat_lines=2");
        }
        if(wrong) std::printf("PGP_BAD images=%u\n",wrong);
        require(!wrong,"image mismatch");
        // Reuse in a different order, including the shared line state.
        for (UINT i:{6u,2u,4u,3u,0u,1u,5u,0u})
            require(programs[i].draw(s,Scene::index(i))==gold[i],"repeat mismatch");
        std::printf("PGP_PIXELS mode=%s base=7 extra=57 reused=8 draws=72 equal=294912 different=0\n",
                    partial?"partial":"generic");
    }
    if (!info) {
        std::puts("PGP_COMPARE debug=0");
        return;
    }
    auto issues=info->GetNumStoredMessages();
    bool errors=false;
    UINT depthNotices=0;
    for (UINT64 i=0;i<issues;++i) {
        SIZE_T n=0;
        info->GetMessage(i,nullptr,&n);
        Buffer tmp(n);
        auto* msg=reinterpret_cast<D3D12_MESSAGE*>(tmp.data());
        check(info->GetMessage(i,msg,&n),"read validation");
        if (msg->Severity<=D3D12_MESSAGE_SEVERITY_ERROR) errors=true;
        if (std::strstr(msg->pDescription,"DSVFormat should be DXGI_FORMAT_UNKNOWN")) ++depthNotices;
    }
    diagnostics();
    require(!errors,"D3D12 validation failed");
    info.Reset();
    std::printf("PGP_PASS inputs=3 partials=3 debug_messages=%llu dsv_notices=%u errors=0 game=0 physical=0\n",
                issues,depthNotices);
}

void benchmark(Scene& s,std::string_view mode,UINT count) {
    const bool partial=mode=="partial",classic=mode=="classic";
    const bool early=mode=="staged" || mode=="filtered";
    const bool indexed=mode=="indexed";
    StartupIndex index;
    require((partial || classic || early || indexed || mode=="generic") && (count==4 || count==7 || count==64),"args");
    Staged staged;
    Object collection;
    std::array<Program,64> programs;
    ULONG64 c0=0,c1=0;
    require(QueryProcessCycleTime(GetCurrentProcess(),&c0)!=0,"cycles start");
    const auto begin=Clock::now();
    if (partial) collection=prepare(s);
    if (early) staged.prepare(s,mode=="filtered");
    if (indexed) index.prepare(s);
    const auto live=(partial || early || indexed)?Clock::now():begin;
    auto first=live;
    for (UINT i=0;i<count;i++) {
        if (classic) programs[i].classic(s,s.states[i]);
        else if (indexed) index.get(s,i,programs[i]);
        else if (early) staged.get(s,i,programs[i]);
        else if (partial) programs[i].adaptive(s,i,collection.Get());
        else programs[i].link(s,i,nullptr);
        if (!i) first=Clock::now();
    }
    const auto end=Clock::now();
    require(!indexed || index.hits==4,"index hits");
    require(!early || (staged.hits==4 && staged.compared==(staged.filtered?4u:count)),
            "unexpected staged hit or comparison count");
    require(QueryProcessCycleTime(GetCurrentProcess(),&c1)!=0 && c1>c0,"cycles end");
    std::printf("PGP_RUN mode=%s count=%u prep_ns=%lld first_ns=%lld live_ns=%lld cpu_cycles=%llu\n",
        mode.data(),count,ns(live-begin).count(),ns(first-live).count(),ns(end-live).count(),c1-c0);
}
} // namespace pgp

int main(int argc,char** argv) try {
    std::setvbuf(stdout,nullptr,_IONBF,0);
    const bool verify=argc==2 && std::string_view(argv[1])=="check";
    const bool capture=argc==2 && std::string_view(argv[1])=="capture";
    const bool bind=argc==2 && std::string_view(argv[1])=="bind";
    const bool normal=argc==2 && std::string_view(argv[1])=="normal";
    if (!verify && !capture && !bind && !normal && argc!=3) return 2;
    pgp::Scene scene(verify || bind);
    if (verify || normal) pgp::verify(scene);
    else if (bind) {
        auto shared=pgp::prepare(scene);
        bool blocked=false;
        try { pgp::Program{}.link(scene,0,shared.Get()); }
        catch(const std::runtime_error& e) { blocked=std::string_view(e.what())=="partial non-triangle"; }
        pgp::require(blocked,"unfiltered line");
        for (UINT i=1;i<7;i++) pgp::Program{}.link(scene,i,shared.Get());
        pgp::diagnostics();
        std::puts("PGP_LINK triangles=6/6 blocked_lines=1");
    }
    else if (capture) {
        for (bool partial:{false,true}) {
            pgp::Capture sink(scene.signature,partial?L"split.sodb":L"whole.sodb");
            if (partial) pgp::prepare(scene,&sink);
            for (UINT i=partial?1u:0u;i<7;i++) pgp::Program{}.link(scene,i,nullptr,&sink);
            pgp::require(sink.count==(partial?6:7) && sink.hasCollection==partial,"capture count");
            std::printf("PGP_SODB partial=%u variants=%u collections=%u\n",unsigned(partial),sink.count,unsigned(partial));
        }
    }
    else pgp::benchmark(scene,argv[1],std::stoul(argv[2]));
    return 0;
} catch (const std::exception& error) {
    pgp::diagnostics();
    std::fprintf(stderr,"PGP_FAIL %s\n",error.what());
    return 1;
}
