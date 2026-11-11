#include "QueueIdle.h"
int main(){
 ID3D12Device a,b;ID3D12CommandQueue qa(&a),qb(&b);
 {
  QueueIdle first(&qa),second(&qb);
  assert(qa.refs==2&&qb.refs==2);
  assert(first.Wait()==S_OK&&second.Wait()==S_OK);
  assert(a.created==1&&b.created==1&&a.refs==1&&b.refs==1);
  qa.removed=true;assert(first.Wait()==DXGI_ERROR_DEVICE_REMOVED);
  assert(second.Wait()==S_OK);qa.removed=false;
 }
 assert(qa.refs==1&&qb.refs==1&&handles==0);
 {
  QueueIdle owner(&qa);qa.complete=false;waitResult=WAIT_TIMEOUT;
  assert(owner.Wait()==DXGI_ERROR_WAS_STILL_DRAWING);
  auto* pending=a.last;int signals=qa.signals;
  waitResult=WAIT_OBJECT_0;assert(owner.Wait()==DXGI_ERROR_WAS_STILL_DRAWING);assert(qa.signals==signals);
  pending->value=1;qa.complete=true;assert(owner.Wait()==S_OK);
  qa.signalResult=-37;assert(owner.Wait()==-37);qa.signalResult=S_OK;
  qa.complete=false;pending->registerResult=-39;assert(owner.Wait()==-39);
  pending->registerResult=S_OK;pending->value=UINT64_MAX;
 }
 assert(handles==0&&qa.refs==1);
 {
  QueueIdle owner(&qa);qa.deviceResult=-41;assert(owner.Wait()==-41);qa.deviceResult=S_OK;
  a.createResult=-43;assert(owner.Wait()==-43);a.createResult=S_OK;
  failEvent=true;assert(FAILED(owner.Wait()));failEvent=false;
  qa.complete=true;assert(owner.Wait()==S_OK);
 }
 {
  QueueIdle owner(&qa);qa.complete=false;waitResult=WAIT_TIMEOUT;
  assert(FAILED(owner.Wait()));
 }
 assert(qa.refs==2&&handles==1);DeferredRelease::Collect();assert(qa.refs==2);
 a.last->value=1;DeferredRelease::Collect();assert(qa.refs==1&&handles==0);
 {
  QueueIdle owner(&qa);qa.complete=false;waitResult=WAIT_OBJECT_0;
  onWait=[&]{a.last->value=1;};assert(owner.Wait()==S_OK);onWait={};
  waitResult=WAIT_FAILED;assert(owner.Wait()==HRESULT_FROM_WIN32(GetLastError()));
  a.last->value=UINT64_MAX;
 }
 {
  qa.complete=true;qb.complete=true;
  QueueIdleSet old,next;IUnknown* oldInputs[]={&qa,&qa};IUnknown* newInputs[]={&qb};
  assert(old.Capture(2,oldInputs)==S_OK);assert(qa.refs==2); // deduplicate the same per-buffer queue
  assert(old.Wait()==S_OK);assert(next.Capture(1,newInputs)==S_OK);assert(qb.refs==2);
  old=std::move(next);assert(qa.refs==1&&qb.refs==2);assert(old.Wait()==S_OK);
 }
 assert(qa.refs==1&&qb.refs==1&&handles==0);
 {
  QueueIdleSet group;group.Add(&qa);group.Add(&qb);
  qa.complete=false;qb.complete=true;waitResult=WAIT_TIMEOUT;
  assert(group.Wait()==DXGI_ERROR_WAS_STILL_DRAWING);
  assert(b.last->value>0); // all owners get their markers even if the first failed
  a.last->value=1;assert(group.Poll()==S_OK);
 }
 QueueIdle missing(nullptr);assert(FAILED(missing.Wait()));
}
