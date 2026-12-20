// Compare a revealed wall against the same wall in the same frame. No model
// history or synthetic afterimage is supplied. A difference comes from Fast.
int cronos(Gpu& gpu, Surrogate& net, const char* shaders)
{
    Mode mode{"cronos",0,2,true,false,false,false};
    mode.trail=true;
    bool clean=true;
    mode.gainOnly=true; // the pre-SR path, without a supplied depth texture.
    Clip neutral;
    for (int kind : {-2,-3,1,2,3})
    {
        mode.method=std::min(kind,0);
        mode.name=kind<0 ? "cronos-legacy" : "cronos-fast";
        mode.strength=kind>0 ? float(kind) : 2.f;
        auto clip=run(gpu,net,shaders,mode);
        if (kind==2) neutral=clip;
        if (kind==3) require(clip!=neutral,"Fast strength stopped working");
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
            std::printf("TRAIL path=%s setting=%d scene=%u sum=%u peak=%u over1=%u tail=%u samples=%u\n",
                        mode.name,std::abs(kind),scene,sum,peak,nonzero,tail,n);
        }
    }
    require(clean,"Moving panel left a trail on the uncovered wall");
    std::puts("PASS Cronos reveal and stop, two and three real passes, Fast 1.00/2.00/3.00");
    return 0;
}
