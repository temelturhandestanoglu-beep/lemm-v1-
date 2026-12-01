import sys
from pathlib import Path
d=Path('/tmp/lemb3-readonly-review')
root=Path('/workspace/lemmylevni-src')
driver=root/'tests/test_fg_retained116.py'
sys.path.insert(0,str(driver.parent))
ns={'__file__':str(driver)}
exec(driver.read_text().split('    records = []')[0]+'    return code\n',ns)
text=ns['run'](d)
def rep(old,new):
 global text
 assert text.count(old)==1,(old,text.count(old))
 text=text.replace(old,new)
rep('ULONG refs=1; IUnknown* identity=this;', 'ULONG refs=1; IUnknown* identity=this;')
rep('expect(refs>0,"AddRef after final release");return ++refs;', 'expect(identity->refs>0,"AddRef after final release");return ++identity->refs;')
rep('expect(refs>0,"release after destruction");return --refs;', 'expect(identity->refs>0,"release after destruction");return --identity->refs;')
rep('static unsigned creates=0,retires=0,sdkRefs=2;', '''static bool strictDestroy=false;
static std::atomic<bool> intercept=false, stopped=false, proceed=false;
static unsigned creates=0,retires=0,sdkRefs=2;''')
rep('if(!retireOk)return false;', '''if(!retireOk)return false;
     if(strictDestroy && static_cast<IDXGISwapChain*>(context)->refs>sdkRefs){
       std::cerr<<"destroy rejected, hook-owned refs="<<static_cast<IDXGISwapChain*>(context)->refs-sdkRefs<<"\\n";return false;}
''')
rep('ULONG o_FGRelease(IUnknown* p){return p->IUnknown::Release();}', '''ULONG o_FGRelease(IUnknown* p){
 auto count=p->IUnknown::Release();
 if(intercept.exchange(false)){stopped.store(true);while(!proceed.load())std::this_thread::yield();}
 return count;
}''')
rep('if(mode=="zero-base")sdkRefs=0;', 'if(mode=="zero-base" || mode=="strict-zero")sdkRefs=0;')
rep(' auto* old=sc;', ''' auto* old=sc;
 if(mode=="strict-zero"){
    strictDestroy=true;old->Release();
    auto hr=create(&w2,&q2);std::cerr<<"hr="<<hr<<" retire="<<retires<<" create="<<creates<<" old_refs="<<old->refs<<"\\n";
    return hr==S_OK&&creates==2 ? 0 : 1;
 }
 if(mode=="release-race"){
    intercept=true;
    std::thread releaser([&]{old->Release();});
    while(!stopped.load())std::this_thread::yield();
    auto reused=create(&w1,&q1);
    expect(reused==S_OK&&old==sc&&old->refs==sdkRefs+1,"live caller has reacquired old chain");
    proceed.store(true);releaser.join();
    auto hr=create(&w2,&q2);std::cerr<<"hr="<<hr<<" retire="<<retires<<" create="<<creates<<" old_refs="<<old->refs<<"\\n";
    return hr==E_NOINTERFACE&&retires==0 ? 0 : 1;
 }
 if(mode=="release-alias"){
    auto* alias=&chains[3];alias->identity=old;alias->hooked=true;
    alias->AddRef();old->Release();expect(alias->Release()==sdkRefs,"one game ref transferred to/from alias");
    auto hr=create(&w2,&q2);std::cerr<<"hr="<<hr<<" retire="<<retires<<" create="<<creates<<" old_refs="<<old->refs<<"\\n";
    return hr==S_OK&&creates==2 ? 0 : 1;
 }''')
(d/'focused.cpp').write_text(text)
