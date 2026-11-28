#!/usr/bin/env python3
"""Drive real bridge receipt/answer/drop paths after a zero-wire worker expiry."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import test_host_deadline102 as previous

DRIVER = r'''
int main(int argc,char** argv){
 Probe p; const std::string test=argv[1];
 p.exchange.noWireFixture=true;p.exchange.active=true;
 p.frameAcknowledged=(test!="first-unposted");
 if(test=="wrong-local-identity")++p.exchange.unposted.key.session;
 if(test=="large-text-count")p.exchange.unposted.frame.textCount=99;
 const bool before=p.frameAcknowledged;
 const bool accepted=p.Answer();
 if(test=="wrong-local-identity"){
  if(accepted||!p.quarantined||p.host.kills!=1||releases)return 9;
 }else{
  if(accepted||p.pending||p.quarantined||p.disabled||p.host.kills||releases||
     p.frameAcknowledged!=before||!p.childHidden||!p.localIpcSkipped||p.status.bridged)return 1;
  if(test!="large-text-count"&&(typed!=L"abcde"||p.status.typed))return 2;
  if(test=="large-text-count"&&(typed.size()!=18||p.status.typed))return 3;
  // Reading Answer twice cannot restore text twice or invent a receipt.
  const auto saved=typed;
  if(!p.Answer()||typed!=saved||p.status.bridged)return 4;
  if(test=="retry-valid"){
   p.exchange.noWireFixture=false;collectOk=true;answer.frame=8;answer.generation=4;
   p.pending=8;p.localIpcSkipped=false;
   if(!p.Answer()||!p.frameAcknowledged||p.quarantined||p.childHidden||p.status.bridged!=1)return 5;
  }
 }
 std::cout<<"PASS "<<test<<"\n";
}
'''

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    bridge = (previous.ROOT/'tools/dx9-x86/bridge.h').read_text()
    probe = previous.ACK.replace('// @IPC_HELPERS@', previous.bridge_helpers(bridge))
    for tag, method in [('IPC_DEADLINE','uint64_t IpcDeadline()'), ('DOWN','void Down()'),
                        ('FAULT','void Fault('), ('ANSWER','bool Answer()'), ('DROP','void Drop()'),
                        ('ENSURE','bool Ensure(')]:
        probe = probe.replace('// @'+tag+'@', previous.definition(bridge, '    '+method))
    probe = probe[:probe.index('int main(')] + DRIVER
    source = args.out/'bridge.cpp'
    source.write_text(probe)
    binary = args.out/'bridge'
    built = subprocess.run(['c++','-std=c++20','-g','-O1','-fsanitize=address,undefined',
                            '-fno-pie','-no-pie',str(source),'-o',str(binary)], text=True, capture_output=True)
    (args.out/'compile.log').write_text(built.stdout+built.stderr)
    if built.returncode:
        print(built.stderr)
        return built.returncode
    cases=[]
    for name in ('gameplay-unposted','first-unposted','retry-valid','wrong-local-identity','large-text-count'):
        result=subprocess.run([str(binary),name],text=True,capture_output=True,timeout=10,
                              env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
        (args.out/(name+'.log')).write_text(result.stdout+result.stderr)
        cases.append({'case':name,'exit_code':result.returncode})
        print(name,result.returncode,result.stdout.strip())
    (args.out/'results.json').write_text(json.dumps({'cases':cases,'scope':
        'Production Receipt/Answer/Drop with explicit completed Exchange boundary double. No Windows or GPU execution.'},indent=2)+'\n')
    return int(any(row['exit_code'] for row in cases))

if __name__ == '__main__':
    raise SystemExit(main())
