// Drive the real preset solver, host, DRS extent, optional grid vote and
// ordinary model admission together. A draw is tagged by its fresh input.
namespace audit222 {
using Grid=Bridge::Grid;
struct Size{UINT w,h;};
Grid preset(Size out,UINT i) {
    if(!i)return {out.w,out.h,out.w,out.h};
    const auto solved=solved::MakeGrid(out.w,out.h,solved::Preset(int(i)));
    return {out.w,out.h,solved.workWidth,solved.workHeight};
}
struct Driver:Bridge {
    Config& cfg=*Config::Instance();
    UINT accepted=0,missing=0;
    Driver(Size out,UINT from,UINT to,UINT mode,UINT colour,UINT vectors=34) {
        foveationGrid=preset(out,from);
        request=preset(out,to);
        width=out.w; height=out.h;format=colour;
        s.texture.desc={out.w,out.h,colour};
        auto& g=s.geometry;
        g.width=g.motionWidth=s.net.width=s.net.renoWidth=foveationGrid.workWidth;
        g.height=g.motionHeight=s.net.height=s.net.renoHeight=foveationGrid.workHeight;
        g.colourFormat=from?28:colour;
        s.net.format=ColourFormat(g.colourFormat).vk;
        cfg.flags|=MZ_NR_FRAME_FLAG_ORIGINAL_MODEL;
        s.net.original=true;
        g.motionFormat=vectors;
        if(!vectors)g.motionWidth=g.motionHeight=0;
        cfg.MochizukiTemporal.value=vectors!=0;
        backend.api->presentMotion=DXGI_FORMAT_UNKNOWN;
        backend.observe(vectors);
        converted=cfg.MochizukiJitterHistory.value=vectors==16;
        s.controls.drsMode=mode;
        s.applyDrs(g,{g.width,g.height,g.colourFormat});
        assert(!g.bucketed);
    }
    bool arrived() const{
        return s.geometry.width==request.workWidth && s.geometry.height==request.workHeight &&
               s.net.width==request.workWidth && s.net.height==request.workHeight &&
               s.net.format==ColourFormat(request.Active()?28:format).vk &&
               s.geometry.motionFormat==(cfg.MochizukiJitterHistory.value?16u:34u) &&
               s.net.int4==bool(cfg.flags&MZ_NR_FRAME_FLAG_INT4) && s.installed && !s.building && !s.gridBuild;
    }
    bool draw() {
        const bool active=choose();
        const bool toggle=s.net.int4!=bool(cfg.flags&MZ_NR_FRAME_FLAG_INT4);
        const auto& g=foveationGrid;
        const bool ok=s.frame(g.workWidth,g.workHeight,false,active?28:format,toggle,!temporal?0:converted?16:34,true);
        if(ok){
            backend.observe(temporal?s.geometry.motionFormat:0,gridHeld);
            assert(s.input==s.output);
            if(!arrived() && request.workWidth!=g.workWidth)assert(!eligible);
            ++accepted;
        }else ++missing;
        return ok;
    }
};
unsigned profiles(const Size* sizes, int count, unsigned seed) {
    unsigned tested=0,blocked=0,missing=0;
    for(int n=0;n<count;++n)for(UINT from=0;from<4;++from)for(UINT to=0;to<4;++to) if(from!=to)
    for(UINT mode:{0u,1u})for(UINT format:{28u,87u}) {
        const auto out=sizes[n];
        Driver d(out,from,to,mode,format);
        const UINT doneAt=1+seed%7;
        seed=1664525u*seed+1013904223u;
        for(UINT i=1;i<=100000;++i) {
            if(i>doneAt && d.s.building && !d.s.buildDone)d.s.done();
            if(!d.draw() || d.arrived())break;
        }
        ++tested;
        missing+=d.missing;
        if(!d.arrived()) {
            ++blocked;
            std::printf("grid %ux%u %u->%u mode=%u fmt=%u old=%u reason=%s starts=%d installed=%d\n",
                  out.w,out.h,from,to,mode,format,d.accepted,d.s.lastDecision,d.s.launches,d.s.installed);
        }else {
            assert(d.accepted==doneAt+1 && d.s.installed==1 && d.s.launches==1 && !d.s.geometry.bucketed);
            for(int j=0;j<4;++j)assert(d.draw() && d.arrived() && !d.s.geometry.bucketed);
        }
    }
    assert(tested==unsigned(count)*48);
    std::printf("grid profiles=%u not_installed=%u missing=%u\n",tested,blocked,missing);
    return missing+blocked;
}
unsigned models() {
    unsigned errors=0;
    for(int scenario=0;scenario<3;++scenario){
        Driver d({1920,1080},scenario==0?2u:0u,scenario==0?3u:1u,1,28);
        auto& s=d.s;
        if(scenario==1)s.vk.buildQueue=s.vk.queue;
        if(scenario==2)s.budget=3070ull<<20; // model fits, model + second grid does not
        unsigned wrong=0;
        for(int i=1;i<=100000;++i) {
            if(i==2)d.cfg.flags=MZ_NR_FRAME_FLAG_ORIGINAL_MODEL;
            if(i>3 && s.building && !s.buildDone)s.done();
            d.draw();
            if(i>1 && s.net.int4)++wrong;
        }
        std::printf("model scenario=%d wrong=%u requests=%u accepted=%u missing=%u reason=%s launches=%d installed=%d\n",
                    scenario,wrong,s.input,d.accepted,d.missing,s.lastDecision,s.launches,s.installed);
        if(s.net.int4 || !s.installed || wrong>8 || (scenario!=1 && d.missing))++errors;
    }
    return errors;
}
void drs(){
    // Same pair as the failing 1080p case, but this time the game actually
    // reallocates. No explicit pending vote is allowed to reset auto DRS.
    for(UINT mode=0;mode<=2;++mode) {
        Session s;
        s.controls.drsMode=mode;
        Geometry g;
        g.width=1536; g.height=960;
        s.applyDrs(g,{1536,960,28});
        assert(g.bucketed==(mode==2));
        g.width=1216; g.height=768;
        s.applyDrs(g,{1216,768,28});
        assert(g.bucketed==(mode!=0));
        assert(g.width==(mode?1536u:1216u) && g.height==(mode?960u:768u));
        // Even a completed vote for this subrect does not turn a partial
        // surface into an explicit new baseline.
        s.gridReady=s.gridVoted=true;
        s.builtBuffers=std::make_unique<FrameBuffers>();
        s.builtBuffers->geometry.colourFormat=28;
        g.width=s.buildKey.width=1216;g.height=s.buildKey.height=768;
        s.applyDrs(g,{1536,960,28});
        assert(g.bucketed==(mode!=0));
    }
    Session legacy;
    legacy.net.width=legacy.net.renoWidth=legacy.geometry.width=legacy.geometry.motionWidth=1536;
    legacy.net.height=legacy.net.renoHeight=legacy.geometry.height=legacy.geometry.motionHeight=960;
    const char* why=nullptr;
    assert(!legacy.HoldPresentGrid(1536,960,1216,768,0,28,&why));
    assert(!std::strcmp(why,"drs_aspect") && !legacy.launches);
    std::puts("PASS game step/subrect DRS 0/1/2 and legacy aspect guard");
}
void pressure() {
    Driver d({1920,1080},2,3,1,28);
    auto& s=d.s;
    s.budget=1;
    d.cfg.flags=MZ_NR_FRAME_FLAG_ORIGINAL_MODEL;
    tick=50;
    for(int i=0;i<100000;++i)assert(d.draw() && s.net.int4 && !d.arrived());
    assert(s.reads==2 && !s.launches && s.gridRetry.active && s.buildHold.active);
    assert(s.gridRetry.key.width==1216 && s.buildHold.key.width==1536);
    tick+=kVramRetryMs-1;
    s.budget=3070ull<<20;
    assert(d.draw() && s.reads==2);
    ++tick;
    assert(d.draw() && s.reads==4 && s.launches==1 && !s.gridBuild && s.net.int4);
    s.done();assert(d.draw() && s.installed==1 && !s.net.int4 && !d.arrived());
    s.budget=11805ull<<20;
    tick+=kVramRetryMs-1;
    assert(d.draw() && s.launches==1 && s.reads==4);
    ++tick;
    assert(d.draw() && s.launches==2 && s.reads==5 && s.gridBuild);
    s.done();
    assert(d.draw() && d.arrived() && s.installed==2 && !s.gridRetry.active && !s.buildHold.active);
    std::puts("PASS independent grid/model holds: 100000 fresh frames, 2 initial queries, two recoveries");
}
void stress(unsigned seed){
    // Keep the first failure reproducible. Vary cancellation timing,
    // supersession, active budget and motion while the worker is in flight.
    auto next=[&]{ return seed=seed*1664525u+1013904223u; };
    unsigned submitted=0;
    for(unsigned trial=0;trial<256;++trial) {
        const UINT mv=(next()>>16)&1?34:16;
        Driver d({1920,1080},2,3,(next()>>16)&1,(next()>>16)&1?28:87,mv);
        assert(d.draw());
        auto& s=d.s;
        const unsigned length=20+(next()>>16)%160;
        for(unsigned n=0;n<length;++n){
            const auto r=next()>>16;
            if(r&1)d.cfg.MochizukiJitterHistory.value=!d.cfg.MochizukiJitterHistory.value;
            if(r&2)d.cfg.flags^=MZ_NR_FRAME_FLAG_INT4;
            if(r&4)d.request=preset({1920,1080},(r>>3)%4);
            if(r&32)assert(!d.choose(false));
            s.buildMutex.blocked=r&64;
            s.controlsMutex.blocked=r&128;
            assert(d.draw() && s.output==s.input);
            assert(s.gridBuild && s.geometry.motionFormat==mv && !s.installed && s.launches==1);
            ++submitted;
        }
        s.controlsMutex.blocked=s.buildMutex.blocked=false;
        d.request=preset({1920,1080},3);
        d.cfg.MochizukiJitterHistory.value=mv==34;
        d.cfg.flags=MZ_NR_FRAME_FLAG_ORIGINAL_MODEL;
        for(int step=0;step<6 && !d.arrived();++step) {
            if(s.building && !s.buildDone)s.done();
            assert(d.draw());
        }
        assert(d.arrived() && !s.net.int4 && s.installed==1 && s.launches==2 && s.retired==1);
    }
    std::printf("PASS 256 seeded profile/model/guide/cancellation sequences, fresh transient inputs=%u\n",submitted);
}
unsigned temporalStart() {
    unsigned lost=0;
    for(UINT mv:{0u,16u,34u}){
        Driver d({2560,1440},0,1,1,87,mv);
        d.cfg.MochizukiTemporal.value=false;
        if(mv)d.backend.observe(0); // ordinary menu frame without motion
        assert(d.draw());
        d.cfg.MochizukiTemporal.value=true;
        d.cfg.MochizukiJitterHistory.value=mv!=16;
        for(int i=0;i<136;++i)if(!d.draw())++lost;
        if(lost)continue;
        d.s.done();
        assert(d.draw() && d.s.retired==1 && d.s.geometry.motionFormat==mv);
        assert(d.draw());d.s.done();
        assert(d.draw() && d.arrived() && d.s.installed==1);
    }
    std::printf("grid temporal start lost=%u/408\n",lost);
    return lost;
}
unsigned interrupted() {
    unsigned lost=0;
    for(unsigned mv:{16u,34u}){
        Driver d({2560,1440},0,1,1,87,mv);
        assert(d.draw() && d.s.gridBuild);
        d.cfg.MochizukiJitterHistory.value=mv==34;
        d.request=d.foveationGrid;
        for(int i=0;i<136;++i)if(!d.draw())++lost;
        d.s.done();
        assert(d.draw() && !d.eligible && !d.s.installed && d.s.retired==1);
        assert(!d.choose() && d.eligible && !d.gridHeld && d.converted==(mv==34) && d.s.launches==1);
    }
    std::printf("grid cancellation after jitter change lost=%u/272\n",lost);
    return lost;
}
unsigned jitter(unsigned change,UINT mv) {
    Driver d({2560,1440},0,1,1,87,mv);
    for(unsigned i=1;i<=136;++i) {
        if(change==i)d.cfg.MochizukiJitterHistory.value=mv==34;
        d.draw();
    }
    if(change==68 || !change)std::printf("jitter mv=%u change=%u lost=%u/136\n",mv,change,d.missing);
    if(d.missing)return 1;
    if(change==137)d.cfg.MochizukiJitterHistory.value=mv==34;
    for(int i=0;i<6 && !d.arrived();++i){
        if(d.s.building && !d.s.buildDone)d.s.done();
        d.draw();
    }
    return d.missing || !d.arrived() || d.s.installed!=1;
}
}
void audit(){
    using namespace audit222;
    const unsigned seed=@SEED@;
    std::printf("grid audit seed=%u\n",seed);
    constexpr Size sizes[]={{1280,720},{1366,768},{1600,900},{1920,1080},{2048,1152},{2560,1440},
        {2560,1600},{3440,1440},{3840,1600},{3840,2160},{4096,2160},{5120,2880},{1680,1050}};
    unsigned errors=profiles(sizes,13,seed);
    constexpr Size extra[]={{1920,1200},{2560,1080},{1280,800},{1536,864}};
    errors+=profiles(extra,4,seed^0x1253u);
    errors+=models();
    drs();
    pressure();
    stress(seed);
    errors+=interrupted();
    errors+=temporalStart();
    for(UINT mv:{16u,34u})for(unsigned i=0;i<=137;++i)errors+=jitter(i,mv);
    std::printf("grid regression failures=%u\n",errors);
    assert(!errors);
}
