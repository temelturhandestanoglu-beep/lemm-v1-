// Compare a revealed wall against the same wall in the same frame. No model
// history or synthetic afterimage is supplied. A difference comes from Fast.
int fastReveal(Gpu& gpu, Surrogate& net, const char* shaders)
{
    Mode mode{"reveal",0,2,true,false,false,false};
    mode.trail=true;
    bool clean=true;
    unsigned leaked=0;
    mode.gainOnly=true; // the pre-SR path, without a supplied depth texture.
    Clip neutral;
    for (int kind : {-2,-3,1,2,3})
    {
        mode.method=std::min(kind,0);
        mode.name=kind<0 ? "reveal-legacy" : "reveal-fast";
        mode.strength=kind>0 ? float(kind) : 2.f;
        auto clip=run(gpu,net,shaders,mode);
        if (kind==2) neutral=clip;
        if (kind==3) require(clip!=neutral,"Fast strength stopped working");
        if (kind!=1)
        {
            Mode twin=mode;
            twin.hidePast=true;
            const auto blank=run(gpu,net,shaders,twin);
            unsigned changed=0, samples=0;
            for (unsigned scene=1;scene<std::size(scenes);++scene)
            {
                // Both slot parities, from near-matte to coloured foreground.
                // Follow the same eight newly uncovered columns for four frames,
                // including the pixel next to the current silhouette.
                const unsigned t=6+(scene&1), first=scene*Length+t, edge=7+8*t;
                require(clip[first-1]!=blank[first-1],"Twin histories did not differ");
                for (unsigned i=first;i<first+4;++i)
                {
                    require(!resetFrame(i),"Twin comparison crossed a reset");
                    for (unsigned y=14;y<58;++y)
                        for (unsigned k=3*(W*y+edge-8);k<3*(W*y+edge);++k)
                        {
                            changed+=clip[i][k]!=blank[i][k];
                            ++samples;
                        }
                }
            }
            std::printf("TWIN path=%s setting=%d changed=%u samples=%u\n",mode.name,std::abs(kind),changed,samples);
            require(samples==5*4*44*8*3,"Incomplete twin comparison");
            leaked+=changed;
        }
        unsigned total=0, samples=0;
        for (unsigned scene=0;scene<std::size(scenes);++scene)
        {
            unsigned sum=0,peak=0,tail=0,n=0,nonzero=0;
            for (unsigned t=1;t<Length;++t)
            {
                const unsigned i=scene*Length+t;
                if (resetFrame(i)) continue;
                const auto& frame=clip[i];
                for (unsigned y=14;y<58;++y)
                    for (unsigned x=7+8*std::min(t-1,7u);x<7+8*std::min(t,8u)-1;++x)
                        for (unsigned c=0;c<3;++c)
                        {
                            const int ref=frame[3*(W*y+118)+c];
                            unsigned err=std::abs(int(frame[3*(W*y+x)+c])-ref);
                            if (t>8) {tail+=err;continue;}
                            sum+=err; peak=std::max(peak,err); ++n; nonzero+=err>1;
                        }
            }
            // Include the two-pixel reach of the nonlinear reference filter.
            // No false colour on the flat control, even with object motion.
            if (!n || (!scene && (sum || tail)) || peak>2 || sum>n || tail>n/12) clean=false;
            total+=sum; samples+=n;
            std::printf("TRAIL path=%s setting=%d scene=%u sum=%u peak=%u over1=%u tail=%u samples=%u\n",
                        mode.name,std::abs(kind),scene,sum,peak,nonzero,tail,n);
        }
        // A separate flat-wall bound for each strength and each test kernel.
        // The lowest uncorrected 2.2.2 mean was 42726 / 43428. Keep the
        // average below 0.04 levels without relaxing the peak or stop tests.
        if (kind==2 || kind==3)
            require(samples==43428 && total*25<=samples,"Excess Fast trail on the revealed wall");
    }
    require(leaked==0,"Different past colours survived on the uncovered wall");
    require(clean,"Moving panel left a trail on the uncovered wall");
    mode.trail=false;
    mode.reversing=true;
    for (int kind : {2,3})
    {
        mode.strength=float(kind);
        const auto clip=run(gpu,net,shaders,mode);
        for (int scene=0;scene<int(std::size(scenes));++scene)
        {
            unsigned sum=0, peak=0, over1=0, samples=0;
            for (int t=1;t<int(Length);++t)
            {
                const unsigned i=scene*Length+t;
                if (resetFrame(i)) continue;
                for (int y=16;y<57;++y)
                    for (int x=0;x<int(W);++x)
                    {
                        // Avoid the filter footprint of the current silhouette.
                        if (!reversingPanel(scene,t-1,x,y) || reversingPanel(scene,t,x,y) ||
                            reversingPanel(scene,t,x-2,y) || reversingPanel(scene,t,x+2,y)) continue;
                        for (unsigned c=0;c<3;++c)
                        {
                            const int ref=clip[i][3*(W*y+126)+c];
                            unsigned err=std::abs(int(clip[i][3*(W*y+x)+c])-ref);
                            sum+=err; peak=std::max(peak,err); over1+=err>1; ++samples;
                        }
                    }
            }
            std::printf("TURN Fast=%d scene=%d sum=%u peak=%u over1=%u samples=%u\n",
                        kind,scene,sum,peak,over1,samples);
            require(samples && peak<=2 && over1*100<=samples,"A reversing silhouette left a trail");
        }
    }
    std::puts("PASS reveal, stop and reversal, two and three real passes, Fast 1.00/2.00/3.00");
    return 0;
}
