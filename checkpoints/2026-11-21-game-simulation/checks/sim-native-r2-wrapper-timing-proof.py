from pathlib import Path
import subprocess
import tempfile
for ref in ['8a36d780ef7df5cff3062b641a3e07bd7a8d912c', 'worktree']:
    path = Path('driver.cpp')
    source = path.read_text() if ref == 'worktree' else subprocess.check_output(
        ['git','show',ref+':tests/game_simulation/native/driver.cpp'],text=True)
    start = source.index('DXGI_PRESENT_PARAMETERS p{};',source.index('    HRESULT Present(UINT flags,'))
    end = source.index('        auto delta =',start)
    body = source[start:end]
    program = '''
#include <iostream>
long long clockUs=0;
long long Micros(){return clockUs;}
struct DXGI_PRESENT_PARAMETERS{};
struct Wrapper {
    int PresentImpl(int,int){clockUs+=37;return 20;}
    int Present1Impl(int,int,DXGI_PRESENT_PARAMETERS*){clockUs+=53;return 21;}
};
template<class F> auto Stage(const char*,F f){clockUs+=700;auto r=f();clockUs+=1100;return r;}
int main(){
    Wrapper w; Wrapper* wrapper=&w; int flags=0;
    for(bool one: {false,true}){
''' + body + '''
        std::cout<<one<<" wrapperUs="<<wrapperUs<<" hr="<<hr<<"\\n";
    }
}
'''
    with tempfile.TemporaryDirectory() as d:
        source=Path(d)/'timing.cpp'
        exe=Path(d)/'timing'
        source.write_text(program)
        subprocess.run(['c++','-std=c++20',str(source),'-o',str(exe)],check=True)
        out=subprocess.check_output([str(exe)],text=True)
        print(ref, out,sep='\n')
        if ref=='worktree':
            assert out=='0 wrapperUs=37 hr=20\n1 wrapperUs=53 hr=21\n'
        else:
            assert out=='0 wrapperUs=1837 hr=20\n1 wrapperUs=1853 hr=21\n'
