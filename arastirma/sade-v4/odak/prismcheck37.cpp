// Independent integer RGB8 audit of PRISM37. No renderer or scene generator.
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace std;
using I=int64_t;
using Pixel=array<int,3>;
using Address=array<int32_t,3>;
using Byte=unsigned char;
using Row=array<I,6>;
static_assert(endian::native==endian::little && sizeof(Address)==12);
static void need(bool ok){if(!ok)throw runtime_error("invalid shape, stream or address");}
static int sq(int x){return x*x;}
static int light(Pixel a){return 2126*a[0]+7152*a[1]+722*a[2];}
static int camera(int t){return t<6?t:t<=10?6:t<14?16-t:2;}
static int colour(Pixel a,Pixel b){
    for(int c=0;c<3;c++)a[c]-=b[c];
    return max(abs(a[0]-a[1]),abs(a[2]-a[1]));
}
template<class V>void emit(const V& a){cout.write(reinterpret_cast<const char*>(a.data()),a.size()*sizeof(a[0]));}
int main(int argc,char**argv)try{
    need(argc==11);
    const int W=stoi(argv[2]),H=stoi(argv[3]),L=stoi(argv[4]),fps=stoi(argv[5]),
        cases=stoi(argv[6]),k=stoi(argv[7]),M=stoi(argv[8]),mirror=stoi(argv[9]),n=stoi(argv[10]);
    need(W>=5 && W<=8192 && H>=5 && H<=8192 && L>=7 && L<=128 && (fps==30||fps==60));
    need(cases>=1 && cases<=64 && k>=0 && k<cases && M>=1 && M<=8 && (mirror==0||mirror==1) && n>0 && n<=W*H);
    vector<Address> xyz(n);
    cin.read(reinterpret_cast<char*>(xyz.data()),n*sizeof(Address));
    need(cin.good() && cin.peek()==EOF);
    vector<int> id(W*H,-1);
    vector<int32_t> pos(6*n);
    int last=-1;
    for(int j=0;j<n;j++){
        auto [x,y,s]=xyz[j];
        need(x>=2 && x<W-2 && y>=2 && y<H-2 && s>=1 && s<=L-6 && y*W+x>last);
        id[last=y*W+x]=j;
        for(int a=0;a<6;a++){
            int col=x-camera((a+s)*(60/fps));
            need(col>=0 && col<W);
            pos[a*n+j]=mirror?W-1-col:col;
        }
    }
    emit(pos);
    ifstream file(argv[1],ios::binary|ios::ate);
    const I block=I(2)*L*W*H*3;
    need(file.good() && file.tellg()==block*cases*M);
    vector<Byte> raw(block),pair(36*n);
    vector<Byte> safe(6*n),stable(6*n);
    for(int m=0;m<M;m++){
        file.seekg(block*(m*cases+k));
        file.read(reinterpret_cast<char*>(raw.data()),block);
        need(file.good());
        for(int b=0;b<2;b++)for(int a=0;a<6;a++)for(int j=0;j<n;j++){
            auto [x,y,s]=xyz[j];
            I src=((I(b*L+s+a)*H+y)*W+pos[a*n+j])*3;
            copy_n(raw.data()+src,3,pair.data()+3*((b*6+a)*n+j));
        }
        emit(pair);
        auto get=[&](int b,int a,int j){
            auto p=pair.data()+3*((b*6+a)*n+j);
            return Pixel{p[0],p[1],p[2]};
        };
        Row A{},S{},O{},U{},Away{},Toward{},Cross{},TV{},Common{},Stable{},New{},Safe{},Halo{};
        I patches=0,peak=0;
        for(int j=0;j<n;j++){
            auto [x,y,s]=xyz[j];
            int around[9],count=0;
            for(int v=-1;v<=1;v++)for(int u=-1;u<=1;u++){
                int i=id[(y+v)*W+x+u];
                if(i>=0 && xyz[i][2]==s)around[count++]=i;
            }
            if(count==9)patches++;
            Pixel prev{},prev_event{};
            for(int a=0;a<6;a++){
                Pixel f=get(0,a,j),g=get(1,a,j),e{};
                int sum=0,en=0;
                for(int c=0;c<3;c++){
                    int d=e[c]=f[c]-g[c];
                    A[a]+=abs(d); S[a]+=sq(d);
                    if(a){
                        int before=prev[c],cross=d*before<0?min(abs(d),abs(before)):0;
                        int diff=abs(d)-abs(before);
                        Away[a]+=max(0,diff)+cross; Toward[a]+=max(0,-diff)+cross;
                        Cross[a]+=cross; TV[a]+=abs(d-before);
                        sum+=d-before;en+=sq(d-before);
                    }
                }
                O[a]+=sq(e[0]-e[1])+sq(e[2]-e[1]);
                if(a){
                    Common[a]+=sq(sum);U[a]+=en;peak=max(peak,I(en));
                    int c=colour(f,prev_event);
                    if(!m)stable[a*n+j]=(c==0);
                    Stable[a]+=stable[a*n+j];New[a]+=stable[a*n+j] && c>1;
                }
                if(count==9){
                    int low=2550000,high=0;
                    for(int i:around){int v=light(get(1,a,i));low=min(low,v);high=max(high,v);}
                    bool excess=light(f)>high+10000 || light(f)<low-10000;
                    if(!m)safe[a*n+j]=!excess;
                    Safe[a]+=safe[a*n+j];Halo[a]+=safe[a*n+j] && excess;
                }
                prev=e;prev_event=f;
            }
        }
        auto total=[](Row r){I v=0;for(auto x:r)v+=x;return double(v);};
        cerr<<"PC37 "<<m<<" "<<n<<" "<<patches<<" "<<peak;
        for(auto r:{A,S,O,U,Away,Toward,Cross,TV,Common,Stable,New,Safe,Halo})for(auto v:r)cerr<<" "<<v;
        cerr<<setprecision(17)<<" "<<total(A)/(18.*n)<<" "<<sqrt(total(S)/(18.*n))
            <<" "<<sqrt(total(O)/(12.*n))<<" "<<sqrt(total(U)/(15.*n))<<" "<<total(Away)/(15.*n)<<"\n";
    }
    cout.flush();need(cout.good());return 0;
}catch(const exception& e){cerr<<e.what()<<"\n";return 1;}
