#include <array>
#include <cmath>
#include <algorithm>
#include <iostream>
#include <vector>
#include <string>
#include <stdexcept>
struct Pixel{int index,start;};
struct Played{std::vector<std::vector<int>> shown, rgb;};
int surface=0,eventID=0;
const char* surfaceNames[]={"synthetic"};
const char* eventNames[]={"synthetic"};
void require(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
#include "reversal.inc"
int main(){
    ReturnTrace sum;
    checkReversal();
    for(int j=0;j<531441;++j){
        std::array<int,6> e{};
        int n=j;
        for(int i=0;i<6;i++){e[i]=n%9-4;n/=9;}
        ReturnTrace r;r.add(e);r.validate();sum.add(e);
        bool crossed=false,reverse=false,reborn=false,reborn2=false,nonmonotone=false;
        int away=0,variation=0;
        auto step=[&](int k){return e[k]-e[k-1];};
        for(int i=1;i<=5;i++){
            int isolated=(std::abs(step(i))+std::abs(e[i])-std::abs(e[i-1]))/2;
            require(r.awayAge[i-1]==isolated,"isolated");
            away+=isolated;variation+=std::abs(step(i));
            nonmonotone|=e[i]*e[i-1]<0||std::abs(e[i])>std::abs(e[i-1]);
            for(int k=0;k<i;k++){
                crossed|=e[k]*e[i]<0;
                if(k)reverse|=step(k)*step(i)<0;
                for(int m=k+1;m<i;m++){
                    reborn|=e[k]!=0&&e[m]==0&&e[i]!=0;
                    reborn2|=std::abs(e[k])>2&&std::abs(e[m])<=2&&std::abs(e[i])>2;
                }
            }
        }
        require(bool(r.flips)==crossed&&bool(r.turns)==reverse,"sign properties");
        require(bool(r.reborn)==reborn&&bool(r.reborn2)==reborn2,"returns");
        require(bool(r.monotone)!=nonmonotone&&r.grow+r.cross==away&&r.tv==variation,"motion");
        require(r.late==(!e[0]&&variation!=0),"late");
        std::reverse(e.begin(),e.end());ReturnTrace reversed;reversed.add(e);reversed.validate();
        require(reversed.fade==r.grow&&reversed.grow==r.fade&&reversed.cross==r.cross&&reversed.back==r.back,"reversible");
        for(int& x:e)x=-x;
        std::reverse(e.begin(),e.end());ReturnTrace inverse;inverse.add(e);inverse.validate();
        require(inverse.fade==r.fade&&inverse.grow==r.grow&&inverse.cross==r.cross&&inverse.back==r.back&&inverse.awayAge==r.awayAge,"inversion");
    }
    sum.validate();
    std::cout<<"REXHAUSTIVE "<<sum.paths<<" OK"<<std::endl;
    Played p,q;
    q.shown=q.rgb=p.shown=p.rgb=std::vector<std::vector<int>>(8,std::vector<int>(6,128));
    p.rgb[1][0]=134;
    p.rgb[2][3]=132;
    p.rgb[5][3]=125;
    assessReversal({{0,1},{3,2}},"test",p,q);
}
