"""Check state preservation after DLSSG SetTagForFrame using its production tail."""
from pathlib import Path
import subprocess,tempfile
root=Path(__file__).resolve().parents[1]
src=(root/'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp').read_text()
start=src.index('            if (result != sl::Result::eOk)',src.index('LOG_DEBUG("SetTagForFrame',src.index('bool DLSSG_Dx12::SetResource')))
end=src.index('        SetResourceReady(type, fIndex);',start)+len('        SetResourceReady(type, fIndex);')
h=r'''
#include <cstdio>
namespace sl{enum class Result{eOk,fail};}
enum{D3D12_RESOURCE_STATE_COPY_SOURCE=1,D3D12_RESOURCE_STATE_COPY_DEST=2};
struct Resource{int state;};struct Slot{int state;void* cmdList;Resource* resource;};
int count=0,errors=0,ready=0;
void ResourceBarrier(void* list,Resource* r,int before,int after){++count;if(!list||r->state!=before)++errors;r->state=after;}
void PauseAfterError(){}void SetResourceReady(int,int){++ready;}
bool tag(Slot* inputResource,sl::Result result){int type=1,fIndex=0;(void)inputResource;
{
'''
driver=r'''
return true;}
int main(){
 int cases=0,failed=0;
 for(int state:{1,2,4})for(bool list:{false,true})for(bool ok:{false,true}){
  Resource original{state},copy{D3D12_RESOURCE_STATE_COPY_DEST};
  Slot data{state,list?&copy:nullptr,&original};int before=count;int oldReady=ready;
  bool result=tag(&data,ok?sl::Result::eOk:sl::Result::fail);
  bool good=result==ok && count==before && original.state==state && copy.state==D3D12_RESOURCE_STATE_COPY_DEST && ready-oldReady==int(ok);
  if(!good)++failed;++cases;
 }
 std::printf("tag_tail_cases=%d failures=%d invalid_barriers=%d\n",cases,failed,errors);
 return failed!=0;
}
'''
with tempfile.TemporaryDirectory() as d:
    file=Path(d)/'state.cpp';file.write_text('#include <initializer_list>\n'+h+src[start:end]+driver);exe=file.with_suffix('')
    subprocess.run(['g++','-std=c++20','-O2',str(file),'-o',str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
