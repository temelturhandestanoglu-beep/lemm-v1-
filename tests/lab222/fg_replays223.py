"""Run the same dynamic MFG and CoD2 CPU simulations against three unmodified product headers."""
import argparse
import csv
import hashlib
from pathlib import Path
import subprocess
import tempfile

from fg_three223 import REVS, digest, dump, revisions


def extract(rev,name,root):
    path=root/name
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(subprocess.check_output(['git','show',rev+':'+name]))
    return path


def run(path):
    cli=['g++','-std=c++20','-O2','-UNDEBUG',path.name,'-o','replay']
    subprocess.run(cli,cwd=path.parent,check=True)
    return subprocess.check_output(['./replay'],cwd=path.parent,timeout=180)


def dynamic(root,rev,info):
    header=extract(rev,'OptiScaler/framegen/xefg/XeFG_DynamicCount.h',root)
    fixture=extract(REVS[1],'tests/dynamic222.cpp',root)
    info['dynamic_header']=digest(header)
    info['dynamic_fixture']=digest(fixture)
    whole=fixture.read_text()
    prefix=whole[:whole.index('int main(){')]
    loop=whole[whole.index('    for(double hz:'):whole.index('#ifdef REFERENCE_221',whole.index('    for(double hz:'))]
    # Preserve trial(), sample order and parameters. Print each observation,
    # including older versions that don't meet the newer return criteria.
    replay=root/'tests/record.cpp'
    replay.write_text(prefix+r"""
int main(){
    puts("hz,goal_ratio,wait_fraction,cap,rounding,dip,up,down,peak_multiplier,end_multiplier,first_up_ms,first_down_ms");
"""+loop+r"""
        printf("%.0f,%.12g,%.2f,%d,%d,%d,%d,%d,%d,%d,%.6f,%.6f\n",
               hz,goal,wait,cap,mode,dip,r.up,r.down,r.highest+1,r.count+1,r.rise,r.fall);
    }
}
""")
    data=list(csv.DictReader(run(replay).decode().splitlines()))
    assert len(data)==1080
    info['dynamic_record']=digest(replay)
    info['dynamic_controls_above2']=sum(int(r['end_multiplier'])>2 and r['cap']=='1' for r in data)
    uncapped=[r for r in data if r['rounding']=='2' and r['dip']=='1' and r['cap']=='0']
    info['dynamic_uncapped']={'total':len(uncapped),
                              'returned':sum(r['peak_multiplier']=='3' and r['end_multiplier']=='2' for r in uncapped),
                              'above2':sum(int(r['end_multiplier'])>2 for r in uncapped)}
    if rev!=REVS[0]:
        info['original_dynamic222']=run(fixture).decode().splitlines()
    return data


def cod2(root,rev,info,out):
    header=extract(rev,'tools/dx9-x86/Latency219.h',root)
    model=extract(REVS[1],'tests/latency219.cpp',root)
    fixture=extract(REVS[2],'tests/cod2_latency_audit222.cpp',root)
    info['cod2_header']=digest(header)
    info['cod2_model']=digest(model)
    info['cod2_fixture']=digest(fixture)
    data=run(fixture)
    gaps=list(csv.DictReader(data.decode().splitlines()))
    assert len(gaps)==50364
    info['cod2_rows']=len(gaps)
    info['cod2_csv_sha256']=hashlib.sha256(data).hexdigest()
    info['cod2_aba_late']=[r for r in gaps if r['case']=='aba' and r['late']==r['stock_window']=='1']
    info['cod2_late_all']={case:sum(r['case']==case and r['late']==r['stock_window']=='1' for r in gaps)
                           for case in sorted({r['case'] for r in gaps})}
    if out:
        (out/(rev[:8]+'-cod2.csv')).write_bytes(data)
    return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--raw',type=Path,help='Optional directory for three 50,364-row CoD2 traces')
    parser.add_argument('--candidate',default=REVS[2],help='full candidate commit SHA')
    args=parser.parse_args()
    revs=revisions(args.candidate)
    args.output.mkdir(parents=True,exist_ok=True)
    if args.raw:
        args.raw.mkdir(parents=True,exist_ok=True)
    info={'script_sha256':digest(Path(__file__)),'model_revision':REVS[1],'cod2_driver_revision':REVS[2],
          'compiler':subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
          'flags':['-std=c++20','-O2','-UNDEBUG']}
    runs,gaps=[],[]
    for rev in revs:
        info[rev]={}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            runs.append(dynamic(root,rev,info[rev]))
            gaps.append(cod2(root,rev,info[rev],args.raw))
        print(rev,info[rev]['dynamic_uncapped'],info[rev]['cod2_late_all'],flush=True)
    assert runs[1]==runs[2] and gaps[0]==gaps[1]==gaps[2]
    changes=[i for i in range(len(runs[0])) if runs[0][i]!=runs[1][i]]
    assert len(changes)==36
    with (args.output/'dynamic_diff.csv').open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['revision','scenario',*runs[0][0]],lineterminator='\n')
        writer.writeheader()
        for rev,data in zip(revs,runs):
            for i,r in enumerate(data):
                if i in changes:
                    assert r['cap']=='0' and r['rounding']=='2' and r['dip']=='1'
                    writer.writerow({'revision':rev[:8],'scenario':i+1,**r})
            if args.raw:
                with (args.raw/(rev[:8]+'-dynamic.csv')).open('w',encoding='utf8',newline='') as full:
                    full_writer=csv.DictWriter(full,fieldnames=list(data[0]),lineterminator='\n')
                    full_writer.writeheader()
                    full_writer.writerows(data)
    info['changed_dynamic_20_to_22']=len(changes)
    info['changed_dynamic_22_to_candidate']=0
    info['changed_cod2_rows']=0
    dump(args.output/'replays.json',info)


if __name__=='__main__':
    main()
