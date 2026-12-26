"""Measure the two disjoint parts of the existing temporal metric, with integer checks."""
from pathlib import Path
import sys
D=Path(sys.argv[1])
p=D/'follow.cpp'
s=p.read_text()
tag='auto stats=score(a,b);'
assert s.count(tag)==1
extra="""
                if(kind==0){
                    long sums[2]={},prev[2]={},now[2]={},npart[2]={};
                    for(int t=2;t<int(Length);++t)for(int y=margin;y<int(H)-margin;y++)for(int x=margin;x<int(W)-margin;x++){
                        if(runner(x,y,t,2)||runner(x,y,t-1))continue;
                        if(!runner(x,y,t-2) && !(t>=3 && runner(x,y,t-3)))continue;
                        int z=runner(x,y,t-1,2)?1:0;
                        for(int k=0;k<3;k++){
                            int j=(y*int(W)+x)*3+k;
                            int last=int(a.rgb[t-1][j])-b.rgb[t-1][j],curr=int(a.rgb[t][j])-b.rgb[t][j];
                            sums[z]+=std::abs(curr-last);prev[z]+=std::abs(last);now[z]+=std::abs(curr);npart[z]++;
                        }
                    }
                    require(stats.fluct.n==npart[0]+npart[1] && stats.fluct.sum==sums[0]+sums[1],"invalid fluct split");
                    std::cout<<"KPART "<<hz<<" "<<label[id];
                    for(int z=0;z<2;z++)std::cout<<" "<<npart[z]<<" "<<sums[z]<<" "<<prev[z]<<" "<<now[z];
                    std::cout<<std::endl;
                }
"""
p.write_text(s.replace(tag,tag+extra))
