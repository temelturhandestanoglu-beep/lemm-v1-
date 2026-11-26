#include <cassert>
#include <iostream>
#if __has_include("dlssnr/backend/NrWorkspaceCache.h")
#include "dlssnr/backend/NrWorkspaceCache.h"
using namespace DlssNr::Backend;
int main() {
    NrWorkspaceCache<int,2> cache(100);
    WorkspaceKey a{1,2,3,4,20,20,10,4},b=a,c=a;
    b.width=21;c.width=22;
    cache.Store(a,1,40,100,[]{return false;});
    assert(!cache.Take(a));
    cache.Store(a,1,40,100,[]{return true;});
    cache.Store(b,2,40,100,[]{return true;});
    assert(cache.Take(a)==1);
    cache.Store(a,1,40,100,[]{return true;});
    cache.Store(c,3,40,100,[]{return true;});
    assert(!cache.Take(b));
    assert(cache.Take(a)==1 && cache.Take(c)==3);
    cache.Store(a,4,101,200,[]{return true;}); assert(!cache.Take(a));
    cache.Store(a,4,50,5,[]{return true;}); assert(!cache.Take(a));
    cache.Store(a,5,25,100,[]{return true;}); auto next=a;++next.generation;
    assert(!cache.Take(next));cache.Trim(0);assert(!cache.Take(a));
}
#else
int main(){std::cerr<<"no reusable drained workspace survives a context resize\n";return 1;}
#endif
