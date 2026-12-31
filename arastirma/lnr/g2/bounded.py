"""Optional, bounded long-session recorder, built from a verified copy of the locked bridge."""
import json
from pathlib import Path
import shutil
import subprocess as sp
import tempfile

import game_deps as g
import installer
import trials


def variant():
    path=g.G2/'game/bridge.cpp'
    pins=json.loads((g.G2/'evidence/exam-lock.json').read_text())['files']
    if pins['game/bridge.cpp']!=installer.sha(path):raise ValueError('changed source')
    src=path.read_text()
    emit=src.split('for(auto&r:trace)',1)[1].splitlines()[0]
    head=src.split('out<<"frame,tick,',1)[1].split('"',1)[0]
    code='''
void emit_row(std::ostream& out,const Row& r){''' +emit+ '''}
using Logger=lnr::Blocks<Row,decltype(&emit_row)>;
std::unique_ptr<Logger> recorder;
'''
    def sub(a,b):
        nonlocal src
        if src.count(a)!=1:raise ValueError(a)
        src=src.replace(a,b)
    sub('std::vector<Row> trace;',code+'std::vector<Row> trace;')
    sub('started=true;start=now();','''started=true;start=now();
        if(route==4&&!timing)try {
            recorder=std::make_unique<Logger>("frames.csv","frame,tick,'''+head+'''",&emit_row);
            std::cerr<<"telemetry bytes "<<recorder->payload()<<" row "<<sizeof(Row)<<"\\n";
        }catch(const std::exception& e){std::cerr<<e.what()<<"\\n";++failures;}
    ''')
    sub('trace.push_back({frame','const Row sample={frame')
    sub('drawMs,-1,-1,-1});','''drawMs,-1,-1,-1};
        if (route==4&&!timing){
            if(recorder)try{ recorder->add(sample); }
            catch(const std::exception& e){std::cerr<<e.what()<<"\\n";++failures;}
        } else trace.push_back(sample);''')
    sub('    std::ofstream out("frames.csv");','''    if(route==4&&!timing) {
        if(recorder)try{recorder->finish();}
        catch(const std::exception& e){std::cerr<<e.what()<<"\\n";++failures;}
        recorder.reset();
    } else {
    std::ofstream out("frames.csv");''')
    sub('    std::cerr<<"frames "', '    }\n    std::cerr<<"frames "')
    return '#include "blocks.h"\n'+src


def build(folder):
    folder=g.private(folder)
    folder.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=folder,prefix='bounded-') as temp:
        root=Path(temp)
        (root/'game').mkdir()
        (root/'runtime').mkdir()
        for f in ('game/filter.h','game/target.h','game/blocks.h','runtime/model.h'):
            shutil.copyfile(g.G2/f,root/f)
        (root/'game/bridge.cpp').write_text(variant())
        tree=root/'client'
        shutil.copytree(g.ROOT/'upstream',tree)
        installer.wire(tree)
        e=g.env(g.ROOT,root/'build')
        sp.run(['g++','-std=c++17','-pthread','-Wall','-O3','-c',root/'game/bridge.cpp','-o',tree/'nr.o'],
               env=e,check=True)
        native=g.build(g.ROOT,tree,'nr.o -pthread -lstdc++ -l:libX11.so.6')
        dest=folder/'neverball-trace'
        shutil.copy2(native,dest)
    return dest


def run(folder,model,seconds=1801):
    if seconds not in (180,1801):raise ValueError('invalid duration')
    with installer.locked(False):
        installer.audit()
        binary=build(folder)
        with g.display(g.env(g.ROOT,folder/'server'),folder/'xvfb',800,600) as display:
            r=trials.run(binary,model,folder/'long',4,seconds=seconds,minimum=72,private_display=display)
            installer.diagnose(binary,model,folder/'restart',display,level='map-easy/fence')
        q=trials.confirm(folder/'restart',model,installer.LIVE/'g2cpu')
    return summarize(folder,r,q,seconds)


def summarize(folder,r,q,seconds):
    from game.proof import rows
    import numpy as np
    trace=rows(folder/'long')
    if r['errors'] or r['counts']['missed'] or r['counts']['resizes']<2 or r['all_play']['seconds']<seconds:
        raise ValueError('incomplete session')
    if not np.array_equal(trace['frame'],np.arange(1,len(trace)+1)):raise ValueError('lost rows')
    if 'telemetry bytes 393216 row 96' not in (folder/'long/run.log').read_text():raise ValueError('missing bound')
    last=trace[trace['end']>=trace['end'][-1]-60]
    result=dict(performance=r,reopen=q,rows=int(len(trace)),payload_bytes=393216,
           last_minute_change_KiB=int(last[-1]['rssKiB']-last[0]['rssKiB']))
    with (folder/'bounded.json').open('x') as out:json.dump(result,out,indent=2,allow_nan=False)
    return result
