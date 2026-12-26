// Insert inside the anonymous namespace of isik/after.cpp, before assess().
// The six matched frames have the same input at each tested pixel.
// Report channel trajectories, not the absolute error of a region average.
struct ReturnTrace {
    long long paths=0,first=0,last=0,fade=0,grow=0,cross=0,tv=0,back=0;
    long long monotone=0,turns=0,flips=0,reborn=0,late=0,reborn2=0;
    std::array<long long,5> awayAge{};
    void add(const std::array<int,6>& e) {
        ++paths;
        first+=std::abs(e.front());last+=std::abs(e.back());
        int signedSample=e[0], slope=0,variation=0,away=0;
        bool seen=e[0]!=0, seen2=std::abs(e[0])>2;
        bool returned=false,returned2=false,turned=false,flipped=false;
        for(int u=1;u<6;u++){
            const int prev=e[u-1],now=e[u],a=std::abs(prev),b=std::abs(now);
            const int up=std::max(b-a,0),down=std::max(a-b,0);
            const int across=prev*now<0 ? std::min(a,b) : 0;
            // |now-prev| = down + up + 2*across.
            // Away from zero: up+across. A fast monotone fade adds zero.
            grow+=up;fade+=down;cross+=across;
            away+=up+across;awayAge[u-1]+=up+across;
            variation+=std::abs(now-prev);
            const int delta=now-prev;
            if(slope*delta<0)turned=true;
            if(delta)slope=delta;
            if(signedSample*now<0)flipped=true;
            if(now)signedSample=now;
            returned|=seen && !a && b>0;
            returned2|=seen2 && a<=2 && b>2;
            seen|=b>0;seen2|=b>2;
        }
        monotone+=away==0;
        late+=!e[0] && seen;
        turns+=turned;flips+=flipped;reborn+=returned;reborn2+=returned2;
        tv+=variation;
        // Excess path length, divided by two to count one side of a reversal.
        back+=(variation-std::abs(e.back()-e.front()))/2;
    }
    void validate() const {
        long long away=0;
        for(long long a:awayAge)away+=a;
        require(paths>0 && fade-grow==first-last && tv==fade+grow+2*cross &&
                away==grow+cross && back<=away && back>=0 &&
                monotone+flips<=paths && monotone+late<=paths &&
                reborn<=turns+flips && reborn2<=turns+flips,"reversal identities");
    }
};
void assessReversal(const std::vector<Pixel>& mask,const std::string& name,
                    const Played& a,const Played& b){
    ReturnTrace r;
    for(auto [j,start]:mask)for(int k=0;k<3;k++){
        std::array<int,6> e{};
        for(int u=0;u<6;u++){
            const int t=start+u;
            require(a.shown[t][j+k]==b.shown[t][j+k],"reversal source mismatch");
            e[u]=int(a.rgb[t][j+k])-b.rgb[t][j+k];
        }
        r.add(e);
    }
    r.validate();
    const double p=double(r.paths),d=5.*p;
    // RROW surface event method paths first last fade grow cross away tv back
    //      monotone turned flipped reborn late reborn2 away2 away3 away4 away5 away6
    std::cout<<"RROW "<<surfaceNames[surface]<<" "<<eventNames[eventID]<<" "<<name
             <<" "<<r.paths<<" "<<r.first/p<<" "<<r.last/p
             <<" "<<r.fade/d<<" "<<r.grow/d<<" "<<r.cross/d<<" "<<(r.grow+r.cross)/d
             <<" "<<r.tv/d<<" "<<r.back/d
             <<" "<<r.monotone/p<<" "<<r.turns/p<<" "<<r.flips/p
             <<" "<<r.reborn/p<<" "<<r.late/p<<" "<<r.reborn2/p;
    for(long long v:r.awayAge)std::cout<<" "<<v/p;
    std::cout<<std::endl;
}
void checkReversal(){
    auto test=[](std::array<int,6> e){
        ReturnTrace r;r.add(e);r.validate();return r;
    };
    auto a=test({6,0,0,0,0,0});
    require(a.fade==6&&a.tv==6&&a.monotone==1&&!a.back&&!a.reborn,"fast fade");
    auto b=test({-6,-5,-4,-4,-2,-1});
    require(b.fade==5&&b.monotone==1&&!b.grow&&!b.cross&&!b.turns,"slow fade");
    auto c=test({3,1,1,-2,-1,0});
    require(c.tv==7&&c.back==2&&c.cross==1&&c.grow==1&&c.flips==1&&c.turns==1&&
            !c.reborn&&c.awayAge[2]==2,"crossing and return");
    auto d=test({4,0,0,-3,0,0});
    require(d.reborn&&d.reborn2&&d.flips&&d.turns&&!d.late&&d.back==3&&d.grow==3,"reappearance");
    auto f=test({0,0,0,2,2,4});
    require(f.late&&!f.reborn&&!f.reborn2&&!f.turns&&f.grow==4&&!f.back,"late onset");
    auto g=test({-4,-2,-3,-3,-1,-1});
    require(g.reborn2&&!g.reborn&&!g.flips&&g.turns&&g.grow==1&&g.back==1,"threshold crossing");
    auto h=test({2,1,0,1,0,1});
    require(h.reborn==1&&h.turns==1&&h.grow==2&&h.back==2&&!h.reborn2,"count once");
    auto i=test({255,-255,255,-255,255,-255});
    require(i.tv==2550&&i.cross==1275&&i.back==1020&&i.turns&&i.flips,"full scale");
    auto j=test({1,1,1,1,1,1});
    require(j.monotone&&!j.tv&&j.first==1&&j.last==1,"persistent offset");
    std::cout<<"RCHECK 9 trajectories passed"<<std::endl;
}
