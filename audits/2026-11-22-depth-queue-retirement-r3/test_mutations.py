from pathlib import Path
import json, subprocess, tempfile
p=Path(__file__).resolve().parent
source=(p/'Dx12SceneDepth.h').read_text()
cases={
'no_handoff_wait':('Check(next->Wait(fence.Get(), handoffValue), "new queue handoff wait");','(void)next;'),
'wrong_retirement_queue':('if (FAILED(lane->queue->Signal(lane->fence.Get(), target)))','if (FAILED(queue->Signal(lane->fence.Get(), target)))'),
'drop_on_signal_failure':('if (FAILED(lane->queue->Signal(lane->fence.Get(), target)))\n                continue;','if (FAILED(lane->queue->Signal(lane->fence.Get(), target)))\n                {}'),
'allow_cross_device':('if (d.Get() != device.Get() || !fence)','if (!fence)'),
}
results={}
for name,(a,b) in cases.items():
 assert source.count(a)==1,name
 with tempfile.TemporaryDirectory() as tmp:
  q=Path(tmp)
  (q/'Dx12SceneDepth.h').write_text(source.replace(a,b))
  (q/'test_retirement_contract.py').write_bytes((p/'test_retirement_contract.py').read_bytes())
  run=subprocess.run(['python3',str(q/'test_retirement_contract.py')],capture_output=True,text=True)
  results[name]={'exit_code':run.returncode,'correctly_rejected':run.returncode!=0,'reason':(run.stderr or run.stdout)[-300:].strip()}
 assert run.returncode!=0, name+' mutated implementation unexpectedly passed'
print(json.dumps(results,indent=2,ensure_ascii=False))
