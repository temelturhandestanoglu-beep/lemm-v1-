"""Execute F01–F12 against production contracts/methods; OS/SDK boundaries are CPU doubles."""
import argparse
import ast
import json
import test_proxy_resize_1472 as resize_fixture
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",required=True,type=Path)
    a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    results={};suite={}
    def run(label,args,timeout=180):
        begin=time.monotonic()
        try:
            cp=subprocess.run([str(x) for x in args],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
            log,code=cp.stdout,cp.returncode
        except subprocess.TimeoutExpired as e:log,code=e.stdout or b"",124
        (out/(label+".log")).write_bytes(log)
        suite[label]=dict(exit_code=code,seconds=round(time.monotonic()-begin,3))
        print(label,code,flush=True)
        return code==0
    def subtest(script,label):
        return run(label,[sys.executable,ROOT/"tests"/script,"--out",out/label])
    exe=out/"faults"
    build=run("compile",["c++","-std=c++20","-O1","-Wall","-Wextra","-Werror","-I",ROOT,ROOT/"tests/acceptance103_faults.cpp","-o",exe])
    for fault in ("F01","F02","F03","F04","F05","F06","F12"):
        results[fault]=build and run(fault,[exe,fault])
    wire=subtest("test_host_deadline103.py","x86")
    cases={x["case"]:x["exit_code"] for x in json.loads((out/"x86/results.json").read_text())["cases"]} if wire else {}
    for id,names in {"F07":["exact","partial-read","partial-write","late-transport","bridge-soft-real-then-retire"],
                     "F08":["session","host-old-session","bridge-core-rejected"],"F09":["death","bridge-hard-stall"]}.items():
        results[id]=all(cases.get(k)==0 for k in names)
    # Execute the actual resize proxy hook with the documented retained-reference HRESULT,
    # keep previous geometry, then recover. Native F11 separately forces the COM ref itself.
    results["F11"]=subtest("test_proxy_resize_1472.py","proxy-resize")
    retained=resize_fixture.harness().replace("++nativeCalls;beforeNative=state();calledWidth=w;",
        "if(s->back.refs) {++nativeCalls;return resizeFailure;} ++nativeCalls;beforeNative=state();calledWidth=w;",1)
    marker=' if(test.rfind("scale_",0)==0){'
    recovery=''' if(test=="F11"){
       {ComPtr<ID3D11Texture2D> retained;
        check(swap.GetBuffer(0,&retained)==S_OK && swap.back.refs==1,"retained texture");
        check(HookResize(&swap,2,1600,900,7,0)==resizeFailure,"retained ref blocks native resize");
        checkOld(old);}
       check(swap.back.refs==0,"release held ref");
       check(HookResize(&swap,2,1600,900,7,0)==S_OK && nativeCalls==2,"next resize succeeds");
       check(state().gw==1600 && state().gh==900,"new geometry published");return errors;
    }
'''
    assert marker in retained
    (out/"held.cpp").write_text(retained.replace(marker,recovery+marker))
    f11=run("compile-held",["c++","-std=c++20",out/"held.cpp","-o",out/"held"]) and run("F11",[out/"held","F11"])
    results["F11"] &= f11
    # Use stock S8 generator + production Destroy call. Add only a vendor boundary injection
    # to its generated test translation unit. The x86 game executable remains independent.
    # Creating a helper process corresponds to the x86 architecture only.
    s8src=(ROOT/"tests/test_xefg_shutdown_s8.py").read_text()
    tree=ast.parse(s8src)
    start=next(n.lineno for n in tree.body if isinstance(n,ast.Assign) and
               any(isinstance(t,ast.Name) and t.id=="unit" for t in n.targets))
    globs={"__file__":str(ROOT/"tests/test_xefg_shutdown_s8.py")}
    saved=sys.argv;sys.argv=[globs["__file__"],"--repo",str(ROOT),"--out",str(out/"destroy")]
    try:exec(compile("\n".join(s8src.splitlines()[:start-1]),globs["__file__"],"exec"),globs)
    finally:sys.argv=saved
    probe='''
  if(m=="acceptance-destroy"){
      insideDestroy=[]{
          std::cout<<"DESTROY_ENTERED"<<std::endl;
          std::this_thread::sleep_for(std::chrono::milliseconds(2000));
      };
      auto before=std::chrono::steady_clock::now();
      const bool ok=fg.Shutdown();
      auto ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-before).count();
      std::cout<<"providerDestroyMs="<<ms<<std::endl;
      return !(ok && destroys==1 && releases==1 && ms>=2000);
  }
'''
    driver=globs["driver"].replace(' if(m=="off-is-not-teardown"){',probe+' if(m=="off-is-not-teardown"){',1)
    assert probe in driver
    cpp=out/"destroy/delayed.cpp";cpp.write_text("".join(globs[k] for k in ("header","owned","fixture","bodies"))+driver)
    native=out/"destroy/delayed"
    compile_ok=run("build-destroy",["c++","-include",ROOT/"OptiScaler/diagnostics/HostProgress.h","-include",ROOT/"OptiScaler/framegen/xefg/XeFGPresentObservation.h","-include",
        ROOT/"OptiScaler/framegen/xefg/XeFGCutContinuity.h","-include",ROOT/"OptiScaler/misc/StageTiming103.h","-std=c++20","-O1","-pthread",
        "-I"+str(ROOT/"external/xess/inc/xess_fg"),cpp,"-o",native])
    results["F10"]=False
    if compile_ok and wire:
        # File polling and hard subprocess deadline also cover blocking before the injected call.
        log=out/"delayed-destroy.log"
        with log.open("wb") as writer,subprocess.Popen([native,"acceptance-destroy"],stdout=writer,stderr=subprocess.STDOUT) as child:
            try:
                until=time.monotonic()+3
                while b"DESTROY_ENTERED" not in log.read_bytes() and time.monotonic()<until and child.poll() is None:time.sleep(.005)
                started=b"DESTROY_ENTERED" in log.read_bytes()
                game=started and run("native-progress-during-destroy",[out/"x86/bridge103","bridge-soft-real-then-retire"],1)
                overlapping=child.poll() is None
                results["F10"]=child.wait(timeout=4)==0 and game and overlapping
            except subprocess.TimeoutExpired:child.kill()
    extra=["test_frame_lifecycle103.py","test_frame_lifecycle_dx12_103.py","test_f5_confidence102.py","test_daniel_stage102.py","test_streamline_present_boundary102.py"]
    for script in extra:subtest(script,script.removesuffix(".py"))
    report=dict(scope="CPU production contracts and method bodies; OS/SDK doubles",native_windows=False,game=False,
                faults=results,suites=suite,passed=all(results.values()) and all(x["exit_code"]==0 for x in suite.values()))
    (out/"results.json").write_text(json.dumps(report,indent=2)+"\n")
    return int(not report["passed"])
if __name__=="__main__":raise SystemExit(main())
