// Inject the production export and callers over the same Session as the boundary replay.
// Only the hardware resource constructors, clocks, controls source and command submission are fakes.
@EXPORT@
#define LOG_WARN(...) ((void)0)
struct Config {
    struct Option {bool value; bool value_or_default() const{return value;}};
    Option MochizukiTemporal{true},MochizukiJitterHistory{true};
    UINT passes=1,flags=MZ_NR_FRAME_FLAG_INT4;
    static Config* Instance(){static Config cfg;return &cfg;}
};
struct MochizukiFrameSettings {UINT passes,flags;};
MochizukiFrameSettings MochizukiFrame(const Config& cfg){return {cfg.passes,cfg.flags};}
using D3D12_RESOURCE_STATES=unsigned;
constexpr unsigned D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=64;
constexpr unsigned DXGI_FORMAT_R32_FLOAT=41,DXGI_FORMAT_R16G16B16A16_FLOAT=10;
using Texture=std::shared_ptr<ID3D12Resource>;
int countdown=0;
Texture Make(UINT w,UINT h,UINT format) {
    if(countdown>0 && !--countdown)throw std::bad_alloc();
    auto t=std::make_shared<ID3D12Resource>();
    t->desc={w,h,format};
    return t;
}
struct MochizukiGuides {
    explicit MochizukiGuides(int){}
    Texture gridMotion;
    bool pipeline=false,heap=false;
    void Build(){pipeline=heap=true;}
    @MOTION@
};
namespace solved {
    @PRESETS@
}
namespace AmdPreSr {
    @FRAME@
    namespace Foveation {
        struct Grid {
            UINT width=2560,height=1440,workWidth=2560,workHeight=1440;
            bool Active()const{return width!=workWidth || height!=workHeight;}
        };
        struct Passes {
            explicit Passes(int){}
            bool root=false;
            void Build(){root=true;}
            UINT WarpFormat(UINT format)const{return format==87?28:format;}
            Texture warpedColour,warpedMotion,warpedDepth,output;
            @WARP@
        };
    }
}
struct MochizukiBackend {
    std::atomic<bool> exiting=false;
    std::mutex recordMutex;
    bool ownLists=true,sessionReady=true,firstPassRefused=false,accepted=true;
    int device=0;
    std::unique_ptr<MochizukiGuides> guides;
    Session state,*session=&state;
    struct Api {
        DXGI_FORMAT presentMotion=DXGI_FORMAT_UNKNOWN;
        UINT presentWidth=0,presentHeight=0;
        @POINTER@
    } table,*api=&table;
    MochizukiBackend(){table.holdGridFrame=&MochizukiNrHoldGridFrame;}
    bool SendControls(){return accepted;}
    @HOST@
    void observe(UINT mv,bool retained=false) {
        ID3D12Resource raw,converted;
        AmdPreSr::Frame frame;
        frame.grid.retained=retained;
        frame.motion=&raw;
        MochizukiNrFrameInfo fi{};
        fi.motion=!mv?nullptr:mv==34?&raw:&converted;
        @OBSERVE@
    }
};
struct Bridge {
    using Grid=AmdPreSr::Foveation::Grid;
    MochizukiBackend backend,*mochizuki=&backend;
    Session& s=backend.state;
    UINT format=87,width=2560,height=1440;
    Grid foveationGrid{},request{2560,1440,2240,1344};
    struct {int Get()const{return 0;}}device;
    struct {ID3D12Resource* p; ID3D12Resource* Get()const{return p;}}input{&s.texture};
    struct {bool firstPass=false;}settings;
    std::unique_ptr<AmdPreSr::Foveation::Passes> foveation;
    bool eligible=false,converted=false,gridHeld=false,temporal=true;
    Bridge(){
        s.geometry.motionFormat=16;
        s.geometry.colourFormat=format;
        s.net.format=ColourFormat(format).vk;
        *Config::Instance()={};
        backend.observe(16);
    }
    bool choose(bool record=true,bool flipAfterVote=false) {
        auto grid=request;
        @PRESENT@
        const bool flowValid=true,foveated=grid.Active();
        AmdPreSr::Frame in;
        @ELIGIBLE@
        eligible=in.frameReuseEligible;
        if(gridSettings.passes) {
            auto& cfg=*Config::Instance();
            Config saved=cfg;
            if(flipAfterVote){cfg.passes=4;cfg.flags=0;cfg.MochizukiTemporal.value=cfg.MochizukiJitterHistory.value=false;}
            AmdPreSr::Frame frame;
            @ASSIGN@
            frame=in;
            @FROZEN@
            const auto* api=backend.api;
            @TEMPORAL@
            @JITTER@
            assert(mz.flags==saved.flags && mz.passes==saved.passes);
            if(flipAfterVote)assert(temporalOn==saved.MochizukiTemporal.value);
            temporal=temporalOn && !deferMotion;
            if(flipAfterVote)assert(jitterOn==saved.MochizukiJitterHistory.value);
            converted=jitterOn;
            cfg=saved;
        } else {
            temporal=Config::Instance()->MochizukiTemporal.value;
            converted=Config::Instance()->MochizukiJitterHistory.value;
        }
        if(!record)return false;
        foveationGrid=grid;
        return foveated;
    }
};
void paired(){
    // An unsupported runtime, failed settings and incompatible surfaces cannot vote ready.
    Bridge legacy;
    legacy.backend.table.holdGridFrame=nullptr;
    assert(!legacy.choose() && !legacy.s.launches);
    Bridge blocked;
    blocked.backend.accepted=false;
    assert(!blocked.choose() && !blocked.s.launches);
    Bridge surface;
    surface.width=1920; surface.height=1080;
    surface.request={1920,1080,1920,1080};
    assert(!surface.choose() && !surface.s.launches && surface.foveationGrid.width==1920);
    for(int fail=0;fail<=5;++fail){
        Bridge b;
        assert(!b.choose(true,true) && !b.eligible && b.s.frame());
        assert(!b.choose(false) && !b.foveationGrid.Active());
        b.s.done();
        countdown=fail; // RG32F motion, warp colour, warp vectors, warp Z, unwarp output
        if(fail){
            assert(!b.choose() && !b.eligible && !b.foveation && b.s.frame());
            assert(b.s.retired==1 && b.s.output==b.s.input && !b.s.installed);
            assert(!b.choose() && b.s.frame() && b.s.launches==1);
            tick+=kVramRetryMs;
            assert(!b.choose() && b.s.frame());
            b.s.done();
        }
        assert(b.choose(true,true) && !b.eligible && b.s.frame(2240,1344,false,28));
        assert(b.s.output==b.s.input && b.s.installed==1 && b.foveation);
        auto& f=*b.foveation;
        assert(f.warpedColour->desc.Format==28 && f.warpedMotion->desc.Format==34 &&
               f.warpedDepth->desc.Format==41 && f.output->desc.Width==2560);
        assert(b.backend.guides->gridMotion->desc.Format==16);
        // An unsuccessful B -> C replacement must not overwrite B's bindings.
        auto previous=f.warpedColour;
        b.request={2560,1440,1984,1216};
        assert(b.choose() && b.s.frame()); b.s.done();
        countdown=2;
        assert(b.choose() && b.s.frame() && f.warpedColour==previous && f.warpedMotion->desc.Width==2240);
        // A return to native cancels the failed C; no delayed picture on that call.
        b.request={};
        assert(b.choose() && b.s.frame()); b.s.done();
        assert(!b.choose() && !b.eligible && b.s.frame(2560,1440,false,87));
        assert(!b.choose() && b.eligible && b.s.frame());
    }
    Bridge late;
    late.s.known=false;
    for(int i=0;i<2000;++i){
        assert(!late.choose() && !late.eligible && late.s.frame());
        assert(late.s.output==late.s.input);
    }
    assert(!late.s.launches && late.s.reads==1);
    std::puts("PASS actual host/API vote, frozen controls, current sources, disabled/resize, five allocation faults and recovery");
}
