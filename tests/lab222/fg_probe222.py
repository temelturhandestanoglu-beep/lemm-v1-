"""Run at a pinned repository root. CPU fixtures, virtual time and simulated SDK only."""
import argparse
import csv
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
root = Path.cwd()
rows = []


def fixture(name):
    # Existing tests extract production code. Reuse their entire setup up to main.
    path = root / 'tests/lemmylevni2' / (name + '.py')
    setup, sep, _ = path.read_text(encoding='utf-8-sig').partition('with tempfile.TemporaryDirectory() as ')
    assert sep
    scope = {'__file__': str(path)}
    exec(compile(setup, str(path), 'exec'), scope)
    body, sep, _ = scope['cpp'].partition('int main(')
    assert sep
    return body


def probe(path, body, cases):
    subprocess.run(['g++', '-std=c++20', '-O1', '-pthread', '-I', str(root), '-x', 'c++', '-', '-o', path],
                   input=body, text=True, check=True)
    for case in cases:
        # New process for each case, including the driver's static hold history.
        output = subprocess.check_output([path, *map(str, case)], text=True)
        for row in csv.DictReader(output.splitlines()):
            rows.append(row)


# Change only the existing fake Update. It advances time iff sleep is enabled and accepted.
al2 = fixture('openfg_latency221')
old = 'limit=fps;observed=enable;Clock::time+=std::chrono::milliseconds(lag);return answer;'
assert al2.count(old) == 1
al2 = al2.replace(old, '++updates;limit=fps;observed=enable;if(enable && answer==0) Clock::time+=std::chrono::milliseconds(lag);return answer;')
al2 = al2.replace('int limit=0, lag=0', 'int updates=0,limit=0, lag=0')
al2 += r'''
int main(int argc,char** argv){
 using namespace OpenFG;
 const int n=std::stoi(argv[1]),api=std::stoi(argv[2]);
 std::string test=argv[3];
 AntiLag2 driver;
 driver.dx12_ctx.m_pAntiLagAPI=api==12;
 driver.dx11_ctx.m_pAntiLagAPI=api==11;
 auto& opt=Config::Instance()->OpenFGAntiLagAt4X.on;
 puts("path,api,initial_x,case,step,x,virtual_start_ms,requested,opt_in,sdk_enable,sdk_answer,ret,cap,if_enabled_ms,virtual_elapsed_us,state,expected_enable,expected_state,result");
 int step=0;
 auto start=Clock::now();
 auto call=[&](int x,int t,int delay,int enable,int code){
    assert(Clock::now()<=start+std::chrono::milliseconds(t));
    Clock::time=start+std::chrono::milliseconds(t);
    s_gameFrames=ReflexHooks::n=x-1;
    NoteOwnPresent(Clock::now());
    state=-1;
    lag=delay;
    auto before=Clock::now();
    int hr=driver.al2_sleep();
    auto us=(Clock::now()-before).count();
    ++step;
    bool ok=updates==step && limit==60 && hr==answer && observed==enable && state==code
            && us==(enable && answer==0?1000*delay:0);
    printf("OpenFG,DX%d,%d,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%lld,%d,%d,%d,%s\n",
      api,n,test.c_str(),step,x,t,driver.requested,opt,observed,answer,hr,limit,lag,
      (long long)us,state,enable,code,ok?"PASS":"FAIL");
 };
 if(test=="base"){
    driver.requested=false;call(n,0,1,0,4);
    driver.requested=true;call(n,16,1,n<4,n<4?3:0);
    answer=-1;call(n,32,1,n<4,5);
    answer=0;call(n,48,1,n<4,n<4?3:0);
    call(2,3047,1,n<4,n<4?3:0);
    call(3,3048,1,1,3);
    s_dynamic=true;call(n,3100,1,0,0);
    s_dynamic=false;call(3,6099,1,0,0);call(2,6100,1,1,3);
 }else{
    opt=true;
    if(test=="long"){
        call(n,0,70,1,1);call(n,500,70,1,2);call(n,600,70,0,2);
        call(3,3599,1,0,2);call(3,3600,1,1,3);call(n,3700,1,0,2);
    }else{
        // Product comment and log: 5 holds > 1.5 * 16 ms within 10 s.
        int gap=test=="five_in_eight_seconds"?2000:test=="outside"?2501:100;
        int duration=test=="equal"?24:25;
        if(test=="outside" || test=="equal" || n<4){
            for(int j=0;j<7;++j) call(n,j*gap,duration,1,n<4?3:1);
        }else{
            for(int j=0;j<4;++j) call(n,j*gap,25,1,1);
            call(n,4*gap,25,1,2);
            call(n,5*gap,25,0,2);
            call(n,6*gap,25,0,2);
        }
    }
 }
}
'''
xe = fixture('xefg_al2_217') + r'''
int main(){
 puts("path,x,case,simulated_presents,marker_types,result");
 for(unsigned n=2;n<=6;++n){
    auto a=run(n,n,0,false),b=run(n,n,n,true),c=run(n,1,0,true);
    printf("XeMFG,%u,early_every_present,%u,%s,PASS\n",n,n,a.c_str());
    printf("XeMFG,%u,late_every_real,%u,%s,PASS\n",n,n,b.c_str());
    printf("XeMFG,%u,early_single,1,%s,PASS\n",n,c.c_str());
 }
 xefg_present_queue.exchange(nullptr)->Release();
 assert(!q1.refs && !q2.refs);
}
'''
xell = fixture('xell217') + r'''
int main(){
 puts("path,case,step,sdk_answer,sleep_id,marker_calls,result");
 XeLL x; int device=1;
 for(Id i=1;i<=3;i++){
    x.result=i==2?-1:0;
    x.sleep(i);
    auto before=x.markers;
    x.set_marker(&device,MarkerParams{i,MarkerType::SIMULATION_START});
    bool ok=x.sleeps==i && x.slept==i && (i==2?x.markers==before:x.markers==before+1 && x.marked==i);
    printf("XeLL,sleep_marker,%u,%d,%u,%u,%s\n",i,x.result,x.slept,x.markers-before,ok?"PASS":"FAIL");
 }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'probe'
    probe(exe, al2, ((n, api, case) for api in (11, 12) for n in range(2, 7)
                     for case in ('base', 'short', 'five_in_eight_seconds', 'equal', 'outside', 'long')
                     if n >= 4 or case in ('base', 'short')))
    probe(exe, xe, [()])
    probe(exe, xell, [()])
with args.out.open('w', newline='', encoding='utf-8') as out:
    writer = csv.DictWriter(out, fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
    writer.writeheader()
    writer.writerows(rows)
failed = [r for r in rows if r['result'] != 'PASS']
print(f'{args.out}: {len(rows)} observations, {len(failed)} failures')
raise SystemExit(int(bool(failed)))
