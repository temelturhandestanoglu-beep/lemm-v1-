// This is the observer only. No transfer of measurements into any shader.
namespace {
void countAt(const Played& ref,const Played& pairOnly,const Played& output,int k,int id){
    // For each time, count both directions across a code step of one.
    for(int t=1;t<int(Length);++t){
        long counts[4]={},equal=0,grow=0,shrink=0,magnitude=0;
        for(int y=5;y<int(H)-5;y++)for(int x=5;x<int(W)-5;x++){
            if(cover(x,y,t)||cover(x,y,t-1))continue;
            const int j=(y*int(W)+x)*3;
            auto change=[&](const Played& p){
                auto d=[&](int c){return int(p.rgb[t][j+c])-int(p.rgb[t-1][j+c]);};
                return std::max(abs(d(0)-d(1)),abs(d(2)-d(1)));
            };
            if(change(ref))continue;
            int before=change(pairOnly),after=change(output);
            counts[(before>1)*2+(after>1)]++;
            magnitude+=after;
            if(after!=before){grow+=after>before;shrink+=after<before;}
            else equal++;
        }
        std::cout<<"STEP "<<k<<" "<<id<<" "<<t;
        for(auto v:counts)std::cout<<" "<<v;
        std::cout<<" "<<equal<<" "<<grow<<" "<<shrink<<" "<<magnitude<<std::endl;
    }
}
}
