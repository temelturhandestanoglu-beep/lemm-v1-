"""Compare pinned Sade, menu and configuration implementations offline on Linux x64.

Only temporary profile copies are edited. A failed gate returns 1 after preserving
the measured cells. A missing package, compiler or fixture is an error, never a pass.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import platform
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
REFS = {'220':'ad0e36ff6a0ab158e46c557c46843413590fe635',
        '222':'63312fbb6eed0e4ce8f803119dc171c88f5ac9be',
        'K2':'8bfa168d8acf5b718d45518c34f2af0e6d537dc6'}
ZIPS = {'220':(425753596, '1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c'),
        '222':(392057798, '5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759')}
INI_SHA = '969e5b019ba5dfd9f40e9a618f18669c761da20a25026ef0531e4edb769bd86e'
COMMON = '''OptiScaler/Config.cpp OptiScaler/Config.h OptiScaler/dlssnr/backend/MochizukiBackend.cpp
OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc OptiScaler/dlssnr/backend/Continuity.h
OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrApi.h
OptiScaler/dlssnr/DlssNr_Menu.cpp OptiScaler/dlssnr/amd/GoruntuKoruma.h tests/lemmylevni2/profile218.py
tests/lemmylevni2/case218.py tests/lemmylevni2/nr_menu218.py OptiScaler/dlssnr/backend/ContinuityReuse.h
third_party/mochizuki/windows/src/core/nr_frame_reuse_policy.hpp'''.split()
MODERN = '''tests/lemmylevni2/menu_round222.py OptiScaler/OptiTypes.h OptiScaler/State.h
OptiScaler/dlssnr/amd/DividerMenu222.h OptiScaler/dlssnr/amd/Divider222.h
OptiScaler/framegen/openfg/OpenFG_Bridge.cpp OptiScaler/framegen/openfg/OpenFG_Route.h
OptiScaler/menu/i18n/tr.inl lemmylevni/OKU.md OptiScaler/menu/BenchmarkText222.h OptiScaler/misc/Benchmark222.h'''.split()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def package(path, version):
    with path.open('rb') as stream:
        actual = path.stat().st_size, hashlib.file_digest(stream,'sha256').hexdigest()
    check(actual == ZIPS[version], 'wrong archive '+version)
    with zipfile.ZipFile(path) as z:
        names = ('OptiScaler.ini','OptiScaler.dll','MochizukiNrRuntime.dll')
        check(all(z.namelist().count(k)==1 for k in names), 'missing or duplicate input')
        return dict(size=actual[0], sha256=actual[1], files={k:digest(z.read(k)) for k in names}), z.read(names[0])


def materialize(root, version):
    ref = REFS[version]
    files = COMMON + (MODERN if version!='220' else [])
    if version in ('K2','candidate'):
        files += ['OptiScaler/PassStrengthIni.h','tests/lemmylevni2/locale_round222.py']
    src = {}
    for name in files:
        data = ((ROOT/name).read_bytes() if ref=='worktree' else
                subprocess.check_output(['git','show',ref+':'+name],cwd=ROOT))
        dst = root/name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        src[name] = digest(data)
    header = Path('external/simpleini/SimpleIni.h')
    check(digest((ROOT/header).read_bytes()) == INI_SHA,'simpleini mismatch')
    (root/header).parent.mkdir(parents=True)
    shutil.copyfile(ROOT/header,root/header)
    return src


def extract(root, version):
    # Retain profile218's exact strength table, PassMode217 and Fill. Only replace its passive
    # ImGui input hook. Add neighboring production readers, writers and network request fields.
    lab = root/'tests/lemmylevni2'
    sys.modules.pop('case218',None)
    sys.path.insert(0,str(lab))
    try:
        host = runpy.run_path(str(lab/'profile218.py'))
    finally:
        sys.path.pop(0)
    cfg, hdr, backend, code = [host[k] for k in ('config','header','host','src')]
    part = host['section']
    modern = version!='220'
    check(modern==('EditPassStrength(' in code),'unknown pass memory')
    names = ('OpenFGSpacingRatio OpenFGBrakeMargin FGXeFGFramerateTargetDMFG FGDLSSGFramerateTargetDMFG '
             'LemmyHudGuard NrFoveationCentreWidth MochizukiHistoryStrength '
             'MochizukiAco MochizukiRdna2Int8 MochizukiInt4 MochizukiOriginalModel MochizukiExperimental '
             'MochizukiOptimizedLayers MochizukiSmallOptimizedLayers MochizukiCascadeDetail MochizukiAntiHalo '
             'MochizukiPassEstimate LemmyGuardHalo OpenFGAntiLagAt4X OpenFGMaxGenerated ForceVsync '
             'FGXeFGInterpolationCount FramerateLimit').split()
    if modern:
        names += 'LemmyDualHalo LemmyLookProfile LemmyLookStrength LemmyAutoPostDetail'.split()
    fields = [re.search(r'static constexpr int32_t XeFGMaxInterpolations = [^;]+;', hdr)[0]]
    load = [part(cfg,'MochizukiAco.set_from_config','MochizukiPlacement.set_from_config'),
            part(cfg,'FGXeFGInterpolationCount.set_from_config','FGXeFGUnlockEnabled.set_from_config')]
    save = []
    for key in names:
        fields.append(re.search(r'CustomOptional<[^>]+> '+key+r'\b[^;]*;',hdr)[0])
        if not any(key+'.set_from_config' in block for block in load):
            load.append(re.search(key+r'\.set_from_config\([^;]+;',cfg)[0])
        save.append(re.search(r'(?:ini\.SetValue|PassStrengthIni::SetValue)\([^;]*Instance\(\)->'+key+r'\.[^;]+;',cfg)[0])
    code = code.replace('struct Config {',host['reader']('std::optional<int> Config::readInt')+
                        '\nstruct Config {\n'+'\n'.join(fields)+'\n')
    code = code.replace('void Load() {','void Load() {\n'+'\n'.join(load)+'\n')
    code = code.replace('void Save() {','void Save() {\n'+'\n'.join(save)+'\n')
    api = (root/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrApi.h').read_text()
    flags = '\n'.join(re.findall(r'^#define MZ_NR_FRAME_FLAG_.*',api,re.M))
    code += '\n'+flags+'\n'+part(backend,'struct MochizukiFrameSettings','// mochizuki\'s controls from')
    layer = re.search(r'c\.optimized_layers = [^;]+;',backend)[0]
    code = code.replace('MochizukiNrControls& c) {','MochizukiNrControls& c) {\n'+layer+'\n')
    fake = 'namespace ImGui { bool Combo(const char*,int*,const char*) { return false; } }'
    check(code.count(fake)==1,'picker fixture changed')
    code = code.replace(fake,r'''
namespace ImGui {
int pending=-1;
bool Combo(const char*,int* v,const char*) {
    if(pending<0 || *v==pending) return false;
    *v=pending;
    return true;
}
}''')
    return ('#define MODERN '+str(int(modern))+'\n#include <ranges>\n'+code+'\n'+PROBE)


PROBE = r'''
#include <locale>
#include <clocale>
#include <cassert>
#include <iomanip>
#include <sstream>
void language(const std::string& v) {
    std::locale::global(std::locale::classic());
    if (v=="tr") assert(std::setlocale(LC_NUMERIC,"tr_TR.utf8"));
    if (v=="cpp-tr") std::locale::global(std::locale("tr_TR.utf8"));
    if (v=="en") std::locale::global(std::locale("en_US.utf8"));
}
void select(Config& cfg,int mode) {
    ImGui::pending=mode;
    const auto actual=PassMode217(&cfg);
    assert(actual==mode);
    ImGui::pending=-1;
}
void edit(Config& cfg,float v) {
#if MODERN
    cfg.EditPassStrength(v);
#else
    cfg.MochizukiRenoFastStrength=v;
#endif
}
std::string state(Config& cfg) {
    MochizukiNrControls abi{};
    Fill(cfg,abi);
    auto mz=MochizukiFrame(cfg);
    std::ostringstream out;
    out.imbue(std::locale::classic());
    out<<std::setprecision(9)<<PassMode217(&cfg)<<','<<abi.reno_passes_mode<<','<<abi.reno_fast_sade
       <<','<<abi.reno_fast_method<<','<<abi.reno_fast_strength<<','<<abi.reno_fast_passes_0
       <<','<<SadeRuns(cfg)<<','<<cfg.LemmyGuardHalo.value_or_default()
       <<','<<bool(mz.flags&MZ_NR_FRAME_FLAG_INT4)<<','<<bool(mz.flags&MZ_NR_FRAME_FLAG_ORIGINAL_MODEL)
       <<','<<bool(mz.flags&MZ_NR_FRAME_FLAG_EXPERIMENTAL)<<','<<cfg.MochizukiAco.value_or_default()
       <<','<<abi.optimized_layers<<','<<cfg.OpenFGAntiLagAt4X.value_or_default()
       <<','<<cfg.OpenFGMaxGenerated.value_or_default()<<','<<cfg.FGXeFGInterpolationCount.value_or_default()
       <<','<<cfg.ForceVsync.value_or(false)<<','<<cfg.FramerateLimit.value_or_default();
#if MODERN
    out<<','<<cfg.LemmyDualHalo.value_or_default()<<','<<cfg.LemmyLookProfile.value_or_default()
       <<','<<cfg.LemmyLookStrength.value_or_default()<<','<<cfg.LemmyAutoPostDetail.value_or_default();
#else
    out<<",NA,NA,NA,NA";
#endif
    out<<','<<cfg.OpenFGSpacingRatio.value_or_default()<<','<<cfg.OpenFGBrakeMargin.value_or_default()
       <<','<<cfg.FGXeFGFramerateTargetDMFG.value_or_default()<<','<<cfg.FGDLSSGFramerateTargetDMFG.value_or_default()
       <<','<<cfg.LemmyHudGuard.value_or_default()<<','<<cfg.NrFoveationCentreWidth.value_or_default()
       <<','<<cfg.MochizukiHistoryStrength.value_or_default()<<','<<abi.reno_intensity
       <<','<<abi.reno_resolution_scale<<','<<abi.reno_color_strength;
    return out.str();
}

std::string number(std::optional<float> v) {
    if(!v) return "absent";
    std::ostringstream out;
    out.imbue(std::locale::classic());
    out<<std::setprecision(9)<<*v;
    return out.str();
}
void codecs() {
    std::cout.imbue(std::locale::classic());
    for (bool cap : {true,false}) {
#if !MODERN
        if(!cap) continue;
#endif
        const auto key=cap?"FramerateLimit":"LemmyLookStrength";
        const auto section=cap?"Framerate":"DlssNr";
        auto option=[&](Config& c)->CustomOptional<float>& {
#if MODERN
            if(!cap) return c.LemmyLookStrength;
#endif
            return c.FramerateLimit;
        };
        auto round=[&](const char* writer,const char* reader,const char* action,
                       const char* original,std::optional<float> expected){
            language(writer);
            const auto c_before=std::string(std::setlocale(LC_NUMERIC,nullptr));
            const auto cpp_before=std::locale().name();
            ini.Reset();
            assert(ini.LoadData("[DlssNr]\nMochizukiRenoPassesMode=1\nMochizukiRenoFastStrength=2\n")>=0);
            if(original) assert(ini.SetValue(section,key,original)>=0);
            Config loaded;
            loaded.Load();
            const bool edit=std::string(action)=="edit";
            if(edit) option(loaded)=*expected;
            const auto present=option(loaded).value_as_chosen();
            if(std::string(action)=="temporary") option(loaded).set_volatile_value(cap?120.f:.375f);
            loaded.Save();
            const std::string stored=ini.GetValue(section,key,"absent");
            std::string bytes;
            assert(ini.Save(bytes)>=0);
            assert(std::string(std::setlocale(LC_NUMERIC,nullptr))==c_before && std::locale().name()==cpp_before);
            language(reader);
            ini.Reset();
            assert(ini.LoadData(bytes)>=0);
            Config reopened;
            reopened.Load();
            const auto after=option(reopened).value_as_chosen();
            const auto token=original?original:"absent";
            const bool unchanged=edit || token==stored;
            const bool ok=unchanged && present==expected && after==expected &&
                          (!edit || stored.find(',')==std::string::npos);
            std::cout<<key<<"\t"<<action<<"\t"<<writer<<"\t"<<reader<<"\t"<<token<<"\t"
                     <<number(expected)<<"\t"<<number(present)<<"\t"<<stored<<"\t"<<number(after)
                     <<"\t"<<int(unchanged)<<"\t"<<int(ok)<<"\n";
        };
        for(auto writer:{"C","en","tr","cpp-tr"}) for(auto reader:{"C","en","tr","cpp-tr"}) {
            for(float value : {0.f,cap?59.94f:.75f,cap?200.f:1.f,cap?360.f:.30000007f})
                round(writer,reader,"edit",nullptr,value);
            for(auto mode : {"passive","temporary"}) {
                round(writer,reader,mode,cap?"59,940000":"0,750000",cap?59.94f:.75f);
                round(writer,reader,mode,cap?"59.940000":"0.750000",cap?59.94f:.75f);
                round(writer,reader,mode,"0",0.f);
                round(writer,reader,mode,nullptr,std::nullopt);
                round(writer,reader,mode,"auto",std::nullopt);
            }
        }
        for(auto text: {"nan","inF","-inf","2.5x","1.234,56","59,9,4","1 000","1e90","+.2foo","0x3"})
            round("C","en","invalid",text,std::nullopt);
        if(cap) {
            for(auto text : {"-1","-1,25","1e-20","5.421010862427522e-14","5.4210112e-14",
                             "0.0001","0,0001","0,001","0.009999999","0,009999999"})
                round("C","en","invalid",text,std::nullopt);
            round("C","en","valid","0.01",.01f);
            round("C","en","valid","0,01",.01f);
            round("C","en","valid","0.00999999978",.01f);
            round("C","en","valid","480",480.f);
        }
    }
}

int main(int argc,char** argv) {
    if(argc==2 && std::string(argv[1])=="codec") {codecs();return 0;}
    assert(argc==5);
    language(argv[1]);
    assert(ini.LoadFile(argv[2])>=0);
    Config c;
    c.Load();
    const auto before=state(c);
    std::string snapshot;
    assert(ini.Save(snapshot)>=0);
    for(int i=0;i<20;++i) {
        auto pass=PassMode217(&c);
#if MODERN
        assert(PassMode217(&c,true)==pass);
#else
        assert(PassMode217(&c)==pass);
#endif
        assert(before==state(c));
    }
    std::string viewed;
    assert(ini.Save(viewed)>=0 && viewed==snapshot);
    std::cout<<before<<"\n";
    std::string action=argv[3];
    if(action=="tour") {
        for(int mode : {0,1,2,3,4,5,6,1}) {
            select(c,mode);
            std::cout<<state(c)<<"\n";
        }
    }
    if(action=="pair" || action=="reverse") {
        select(c,1); edit(c,1.25f); std::cout<<state(c)<<"\n";
        select(c,2); edit(c,2.60f); std::cout<<state(c)<<"\n";
        if(action=="reverse") {select(c,1); std::cout<<state(c)<<"\n";}
    }
    if(action=="legacy-edit") {select(c,1);edit(c,1.75f);std::cout<<state(c)<<"\n";}
    if(action!="read") {
        c.Save();
        assert(ini.SaveFile(argv[4])>=0);
    }
}
'''

FIELDS = ('mode fast sade method strength extrapolation sade_gate bright silver_optimized silver_family '
          'small_optimized aco layers al2 openfg_count xefg_count vsync cap dual profile look detail spacing brake xeTarget dlssTarget hud centre history intensity scale color').split()
TRACK = ('MochizukiRenoFastStrength MochizukiRenoSadeStrength MochizukiRenoExtrapolationStrength '
         'FramerateLimit LemmyLookStrength').split()


def fixture(power, halo, profile=0):
    return f"""[DlssNr]
MochizukiRenoPassesMode=1
MochizukiRenoIntensity=0.85
MochizukiRenoResolutionScale=0.75
MochizukiRenoColorStrength=0.70
LemmyHudGuard=0.25
FoveationCentreWidth=0.625
MochizukiHistoryStrength=0.875
MochizukiRenoFastStrength={power}
MochizukiRenoFastUseExtrapolation=false
MochizukiInt4=true
MochizukiOriginalModel=true
MochizukiExperimental=false
MochizukiAco=true
MochizukiOptimizedLayers=Quality
LemmyGuardHalo={str(bool(halo&1)).lower()}
LemmyDualHalo={str(bool(halo&2)).lower()}
LemmyLookProfile={profile}
LemmyLookStrength=0.75
LemmyAutoPostDetail=true
[FrameGen]
OpenFGMaxGenerated=3
OpenFGSpacingRatio=0.9
OpenFGBrakeMargin=1.5
OpenFGAntiLagAt4X=true
[V-Sync]
ForceVsync=true
[XeFG]
InterpolationCount=2
FramerateTargetDMFG=119.5
[DLSSG]
FramerateTargetDMFG=119.5
[Framerate]
FramerateLimit=59.94
[Other]
Unrelated=preserved
""".encode()


def table(path,rows):
    with path.open('w', newline='', encoding='utf-8') as data:
        writer=csv.DictWriter(data,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def compare(work,dst,packages):
    rows, comparisons, rollback, codecs = [], [], [], []
    fields='key action writer reader original expected first saved reopened unchanged ok'.split()
    for version in REFS:
        probe=subprocess.check_output([work/version/'probe','codec'],cwd=work,text=True)
        samples=[dict(version=version,**dict(zip(fields,line.split('\t'),strict=True))) for line in probe.splitlines()]
        check(len(samples)==(248 if version=='220' else 482),'incomplete codec results')
        codecs.extend(samples)
    table(dst/'codec.csv',codecs)
    serial=0

    def call(label,version,data,action,locale='C'):
        nonlocal serial
        serial+=1
        inp,out=work/'in.ini',work/f'out-{serial}.ini'
        inp.write_bytes(data)
        result=subprocess.check_output([work/version/'probe',locale,inp,action,out],cwd=work,text=True)
        check(data==inp.read_bytes(),'input mutated')
        values=[dict(zip(FIELDS,line.split(','),strict=True)) for line in result.splitlines()]
        check(values,'no rows')
        rows.extend(dict(case=label,version=version,locale=locale,action=action,input_sha=digest(data),
                         step=i,**value) for i,value in enumerate(values))
        if action=='read':
            return values,None
        saved=out.read_bytes()
        check(b'Unrelated = preserved' in saved,'unrelated section lost')
        return values,saved

    for version in REFS:
        # A read-only check against the real installation template (K2 uses 2.1.22's).
        call('packaged',version,packages['220' if version=='220' else '222'],'read')

    for power in ('1.00','1.25','2.00','2.60','3.00'):
        for flag in (0,1):
            paired=[]
            for version in REFS:
                label=f'modes-{power}-{flag}'
                states,saved=call(label,version,fixture(power,flag),'tour')
                check([int(x['mode']) for x in states]==[1,0,1,2,3,4,5,6,1], 'mode switch')
                for v in states:
                    check([v[k] for k in FIELDS[7:17]]==[str(flag),'1','1','0','1','0','1','3','2','1'],
                          'network request, halo or timing choice changed')
                    check(int(v['sade_gate'])==int(v['mode']=='1'),'Sade gate')
                    if v['mode']=='1':
                        check((v['sade'],v['method'])==('3','4'),'Sade ABI')
                    if v['mode']=='2':
                        check(v['method']=='0' and v['strength']==v['extrapolation'],'extrapolation ABI')
                reopened=call(label,version,saved,'read')[0][0]
                check(states[-1]==reopened,'matched C restart')
                paired.append([[x[k] for k in FIELDS[:18]+FIELDS[22:]] for x in states])
            check(all(row==paired[0] for row in paired), 'cross-version mode mismatch')

    for profile in (0,1,2):
        for halo in range(4):
            paired=[]
            for version in ('222','K2','candidate'):
                label=f'modern-{profile}-{halo}'
                states,saved=call(label,version,fixture('2.00',halo,profile),'reverse')
                reopened=call(label,version,saved,'read')[0][0]
                check(states[-1]==reopened,'profile changed across save')
                check((reopened['bright'],reopened['dual'],reopened['profile'])==
                      (str(halo&1),str(halo>>1),str(profile)),'protection selection')
                paired.append(states)
            check(all(row==paired[0] for row in paired),'new feature changed')

    for version in REFS:
        for action in ('save','pair','reverse'):
            for write,read in (('C','C'),('en','en'),('tr','C'),('tr','en'),('C','cpp-tr')):
                label=f'{action}-{write}-{read}'
                states,saved=call(label,version,fixture('2.00',3,2),action,write)
                after=call(label,version,saved,'read',read)[0][0]
                before=states[-1]
                mismatch=[k for k in FIELDS if before[k]!=after[k]]
                values={}
                for key in TRACK:
                    m=re.search(r'^'+key+r'\s*=\s*([^\r\n]*)',saved.decode('utf-8-sig'),re.M)
                    values[key]=m[1] if m else '<absent>'
                comparisons.append(dict(version=version,case=label,saved_sha=digest(saved),**values,
                    strength=before['strength'],reloaded_strength=after['strength'],cap=before['cap'],
                    reloaded_cap=after['cap'],look=before['look'],reloaded_look=after['look'],
                    mismatch=' '.join(mismatch),result='KALDI' if mismatch else 'GEÇTİ'))

    for source in ('222','K2','candidate'):
        # Use disposable INIs, never replace a user's real backup.
        for action in ('pair','reverse'):
            label=f'revert-{source}-{action}'
            states,saved=call(label,source,fixture('2.00',3,2),action)
            old=call(label,'220',saved,'read')[0][0]
            check(old['mode']==states[-1]['mode'] and old['strength']==states[-1]['strength'],
                  'last edited shared strength is unreadable in 2.1.20')
            for op in ('save','legacy-edit'):
                legacy,changed=call(label,'220',saved,op)
                new=call(label,source,changed,'read')[0][0]
                if op=='save':
                    check(states[-1]==new,'passive downgrade changed settings')
                else:
                    check(legacy[-1]['strength']=='1.75' and new['strength']=='1.25',
                          'downgrade edit changed independent preference')
                rollback.append(dict(case=label,action=op,old_active=legacy[-1]['strength'],
                                     new_active=new['strength'],old_mode=legacy[-1]['mode'],new_mode=new['mode'],
                                     source_ini=digest(saved),via_220_ini=digest(changed)))
    table(dst/'observations.csv',rows)
    table(dst/'restart.csv',comparisons)
    table(dst/'return.csv',rollback)
    return dict(calls=serial,rows=len(rows),restarts=len(comparisons),
                codec_failures={v:sum(r['version']==v and r['ok']!='1' for r in codecs) for v in REFS},
                restart_failures={v:sum(r['version']==v and bool(r['mismatch']) for r in comparisons) for v in REFS},
                changes={
                    v:{k:sum(k in row['mismatch'].split() for row in comparisons if row['version']==v)
                       for k in FIELDS} for v in REFS})


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('zip220',type=Path)
    ap.add_argument('zip222',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--native',action='store_true',help='also run original profile, language and menu tests')
    ap.add_argument('--candidate',default='worktree')
    ap.add_argument('--jobs',type=int,choices=(1,2,3,4),default=1)
    args=ap.parse_args()
    check(args.candidate=='worktree' or (re.fullmatch('[0-9a-f]{40}',args.candidate) and args.candidate not in REFS.values()),
          'full candidate hash required')
    REFS['candidate']=args.candidate
    dst=args.out.resolve()
    dst.mkdir(parents=True,exist_ok=False)
    gcc=['g++','-std=c++23','-O0','-no-pie','-fsanitize=address,undefined','-fno-sanitize-recover=all']
    meta=dict(tool=digest(Path(__file__).read_bytes()),os=platform.system(),cpu=platform.machine(),
              python=platform.python_version(),compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
              flags=gcc,refs=REFS,simpleini=INI_SHA,packages={},builds={},native={})
    raw={}
    for version,path in [('220',args.zip220),('222',args.zip222)]:
        meta['packages'][version],raw[version]=package(path,version)
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=args.jobs) as pool:
        work=Path(tmp)
        def compile_probe(version):
            root=work/version
            subprocess.run([*gcc,'-isystem','external/simpleini','-I','OptiScaler','-I','OptiScaler/dlssnr/backend',
                            'probe.cpp','-o','probe'],cwd=root,check=True)
            meta['builds'][version]['exe']=digest((root/'probe').read_bytes())

        for version in REFS:
            root=work/version
            src=materialize(root,version)
            probe=root/'probe.cpp'
            probe.write_text(extract(root,version),encoding='utf-8')
            meta['builds'][version]=dict(files=src,source=digest(probe.read_bytes()))
        list(pool.map(compile_probe,REFS))
        meta['comparison']=compare(work,dst,raw)
        if args.native:
            def run_suite(version):
                root=work/version
                lab=root/'tests/lemmylevni2'
                suite=[lab/'profile218.py',lab/'nr_menu218.py',work/'K2/tests/lemmylevni2/locale_round222.py']
                if version!='220':
                    suite.append(lab/'menu_round222.py')
                for test in suite:
                    result=subprocess.run([sys.executable,'-B',test],cwd=root,text=True,capture_output=True)
                    name=version+'-'+test.stem
                    log=(result.stdout+result.stderr).replace(str(work),'<work>')
                    (dst/(name+'.txt')).write_text(log,encoding='utf-8')
                    meta['native'][name]=dict(exit=result.returncode,test=digest(test.read_bytes()))
                    if test.stem=='locale_round222':
                        check(len(re.findall(r'^RESULT ',log,re.M))==8 and 'of 24' in log and
                              result.returncode in (0,1),'incomplete locale probe')
                    else:
                        check(result.returncode==0,'failed '+name)
            list(pool.map(run_suite,REFS))
            meta['native']=dict(sorted(meta['native'].items()))
    meta['outputs']={p.name:digest(p.read_bytes()) for p in sorted(dst.iterdir())}
    (dst/'matrix.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(meta['comparison']))
    return int(meta['comparison']['restart_failures']['candidate']>0 or
               meta['comparison']['codec_failures']['candidate']>0 or any(k.startswith('candidate-') and v['exit'] for k,v in meta['native'].items()))


if __name__=='__main__':
    sys.exit(main())
