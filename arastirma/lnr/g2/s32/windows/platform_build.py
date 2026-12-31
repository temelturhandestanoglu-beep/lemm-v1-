"""Windows-only port of an isolated, verified Neverball 1.6.0 checkout."""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import zipfile

HERE = Path(__file__).resolve().parent
PINS = json.loads((HERE/'pins.json').read_bytes())
FLAGS = ['-target', 'x86_64-windows-gnu', '-O1', '-s']
DLLS = {'SDL2.dll','SDL2_ttf.dll','libjpeg-8.dll','libpng16-16.dll','zlib1.dll','libz-1.dll'}


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        while block := f.read(1024*1024):
            h.update(block)
    return h.hexdigest()


def checked(folder, name):
    p = folder/name
    if (p.is_symlink() or not p.is_file() or p.stat().st_size != PINS[name]['bytes']
            or digest(p) != PINS[name]['sha256']):
        raise ValueError('Distribution mismatch '+name)
    return p


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data)


def pathparts(name):
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or ':' in name or '\\' in name:
        raise ValueError('Unsafe member')
    return path.parts


def compiler(cache, tools):
    native = os.name == 'nt'
    name = 'zigwin.whl' if native else 'zig.whl'
    with zipfile.ZipFile(checked(cache, name)) as archive:
        for member in archive.infolist():
            parts = pathparts(member.filename)
            if member.is_dir() or not parts or parts[0] != 'ziglang':
                continue
            write(tools.joinpath(*parts), archive.read(member))
    exe = tools/'ziglang'/('zig.exe' if native else 'zig')
    if not native:
        exe.chmod(0o700)
    return exe


def unpack(path):
    if path.suffix == '.zst':
        try:
            from compression import zstd
        except ImportError:
            if os.name == 'nt':
                raise RuntimeError('Use CPython 3.14 x64 for zstd')
            blob = subprocess.check_output(['zstd','-qd','--stdout',path])
        else:
            blob = zstd.decompress(path.read_bytes())
        return tarfile.open(mode='r:', fileobj=io.BytesIO(blob))
    return tarfile.open(path, mode='r:gz')


def sdk(cache, target):
    libs = {'libSDL2.dll.a','libSDL2_ttf.dll.a','libjpeg.dll.a','libpng16.dll.a','libz.dll.a'}
    for name in PINS:
        if name.endswith('.whl'):
            continue
        with unpack(checked(cache, name)) as archive:
            for member in archive:
                if not member.isfile():
                    continue
                parts = pathparts(member.name)
                if len(parts)>2 and parts[1]=='x86_64-w64-mingw32':
                    parts = parts[2:]
                elif parts and parts[0]=='ucrt64':
                    parts = parts[1:]
                else:
                    continue
                if not ((parts[0]=='bin' and parts[-1] in DLLS)
                        or (parts[0]=='include' and parts[-1].endswith('.h'))
                        or (parts[0]=='lib' and parts[-1] in libs)):
                    continue
                write(target.joinpath(*parts),archive.extractfile(member).read())
    for name in libs:
        if not (target/'lib'/name).is_file():
            raise FileNotFoundError(name)
    if {p.name for p in (target/'bin').iterdir()} != DLLS:
        raise ValueError('Runtime DLL list')


def replace(s, old, new):
    if s.count(old)!=1:
        raise ValueError('Unexpected version of '+old[:50])
    return s.replace(old,new)


def region(s, first, after, fresh):
    i = s.index(first)
    j = s.index(after, i)
    return s[:i]+fresh+s[j:]


def rewrite(src, text):
    src.write_text(text,encoding='utf8',newline='\n')


def port(tree, g2, pin):
    # Never route a test to Documents, AppData or an existing profile.
    base = tree/'share/base_config.c'
    rewrite(base, region(base.read_text('utf8'), 'static const char *pick_home_path',
        'void config_paths', 'static const char *pick_home_path(void) { return "."; }\n\n'))
    main = tree/'ball/main.c'
    rewrite(main, replace(main.read_text('utf8'), 'if (!main_init(argc, argv))',
                          'SDL_SetMainReady();\n    if (!main_init(argc, argv))'))
    rewrite(tree/'share/version.h', '#define VERSION "1.6.0"\n')
    shutil.copyfile(HERE/'offline.c',tree/'offline.c')
    for rel in ('game/bridge.cpp','game/filter.h','game/target.h','game/blocks.h',
                'runtime/model.h','runtime/cpu.cpp'):
        write(tree/rel,(g2/rel).read_bytes())
    write(tree/'game/port.h',(HERE/'port.h').read_bytes())
    write(tree/'game/pin.h',pin)
    cpu = tree/'runtime/cpu.cpp'
    text = replace(cpu.read_text('utf8'), '    const g2::Model m(argv[1]);',
            '    _setmode(_fileno(stdin),_O_BINARY); _setmode(_fileno(stdout),_O_BINARY);\n'
            '    const g2::Model m(argv[1]);')
    rewrite(cpu, '#include <cstdio>\n#include <io.h>\n#include <fcntl.h>\n'+text)
    cpp = tree/'game/bridge.cpp'
    text = '#include "port.h"\n#include "pin.h"\n'+cpp.read_text('utf8')
    text = region(text,'#include <unistd.h>','namespace {','')
    text = region(text,'    snprintf(buf,sizeof buf,','        enabled&&ready?',
        '    snprintf(buf,sizeof buf,"Neverball | %s %.12s %s | frame %d | %s | %s",lnr_label,lnr_sha,\n')
    text = replace(text, 'g2::Model m(env("G2_MODEL"));',
        'winport::load();\n            require_model(env("G2_MODEL"));\n            g2::Model m(env("G2_MODEL"));\n'
        '            if (m.version!=2 || m.p.size()*4+20!=sizeof(lnr_expected) || \n'
        '                std::memcmp(m.p.data(),lnr_expected+20,m.p.size()*4)) throw std::runtime_error("S32 weight mismatch");\n'
        '            GLint draw=0,attachments=0,units=0;\n'
        '            glGetIntegerv(GL_MAX_DRAW_BUFFERS,&draw);glGetIntegerv(GL_MAX_COLOR_ATTACHMENTS,&attachments);\n'
        '            glGetIntegerv(GL_MAX_TEXTURE_IMAGE_UNITS,&units);\n'
        '            if(draw<int(m.w/4)||attachments<int(m.w/4)||units<int(m.w/4+1)) throw std::runtime_error("GL capability limit");')
    text = replace(text,'            ready=true;',
        '            ready=true;\n            std::cerr<<"LNR loaded "<<lnr_sha<<" "<<lnr_label<<" "<<m.w<<" "<<m.p.size()<<"\\n";')
    text = region(text,'    if(capture && option("G2_PRIVATE_XVFB"))','    if(route){', '''    if (capture) {
        // OpenGL front buffer of this SDL window only. No desktop read.
        GLint previousBuffer=GL_BACK;
        glGetIntegerv(GL_READ_BUFFER, &previousBuffer);
        glReadBuffer(GL_FRONT);
        if(glGetError()==GL_NO_ERROR) snap('P');
        else std::cerr<<"LNR front unavailable\\n";
        glReadBuffer(previousBuffer);
        if(glGetError()!=GL_NO_ERROR) std::cerr<<"LNR front error\\n";
    }
''')
    text = region(text, '        if(frame%120==1){long total=', '        trace.push_back',
                  '        if(frame%120==1)rss=winport::rss_kib();\n')
    text = replace(text, '            processed=frame;',
        '            if(!processed)std::cerr<<"LNR evaluated "<<lnr_sha<<" "<<frame<<"\\n";\n            processed=frame;')
    rewrite(cpp, text)


def objects(tree, name):
    text = (tree/'Makefile').read_text('utf8')
    start = text.index(name+'_OBJS :=')
    files = re.findall(r'([a-z0-9_/]+)\.o\b',text[start:text.index('BALL_OBJS :=' if name=='MAPC' else '\n\n',start)])
    return [p+'.c' for p in files] + ['share/fs_stdio.c','share/zip.c']


def build(zig, libs, tree, builddir, env, wire):
    compiler = str(zig.resolve())
    output = tree/'bin'
    output.mkdir(exist_ok=True)
    flags = FLAGS + ['-Ishare','-I'+str(libs/'include/SDL2'),'-I'+str(libs/'include'),
                     '-DSDL_MAIN_HANDLED','-DENABLE_FETCH=0','-DENABLE_NLS=0']
    items = {'tools': objects(tree,'MAPC'),
             'game': [s for s in objects(tree,'BALL') if s not in ('share/fs_ov.c','share/audio.c')]
                 + ['share/solid_sim_sol.c','share/tilt_null.c','share/hmd_null.c','share/fetch_null.c',
                    'offline.c','game/bridge.cpp'],
             'cpu': ['runtime/cpu.cpp']}
    obj = {}
    builddir.mkdir(exist_ok=True)
    def invoke(*cmd):
        print(' '.join(str(v) for v in cmd), flush=True)
        subprocess.run([compiler,*cmd],cwd=tree, env=env,check=True)
    for source in ['game/bridge.cpp','runtime/cpu.cpp', *dict.fromkeys(items['tools']+items['game'])]:
        if source in obj:
            continue
        oo = builddir/(source.replace('/','_')+'.o')
        obj[source]=oo
        mode = ['c++','-std=c++17'] if source.endswith('.cpp') else ['cc','-std=gnu11']
        invoke(*mode,*flags,'-c',source,'-o',oo)
    common = ['share/solid_sim_sol.c','share/tilt_null.c','share/hmd_null.c','share/fetch_null.c']
    if not set(common) <= set(items['game']):
        raise ValueError('Unsupported build')
    stock = [s for s in items['game'] if s!='game/bridge.cpp']
    items['stock'] = stock
    for name, filename in [('stock','stock.exe'),('tools','mapc.exe'),('game','neverball.exe'),('cpu','g2cpu.exe')]:
        link = [] if name=='cpu' else [str(libs/'lib'/n) for n in ('libjpeg.dll.a','libpng16.dll.a')]
        if name=='game':
            wire(tree)
            for source in ('ball/main.c','ball/game_client.c','ball/game_server.c','ball/st_play.c'):
                oo = builddir/('lnr-'+source.replace('/','_')+'.o')
                obj[source]=oo
                invoke('cc','-std=gnu11',*flags,'-c',source,'-o',oo)
        if name in ('game','stock'):
            link.extend([str(libs/'lib/libSDL2_ttf.dll.a'),str(libs/'lib/libSDL2.dll.a'),
                         '-lopengl32','-lpsapi','-lshell32','-luser32'])
        invoke('cc' if name=='tools' else 'c++',*FLAGS,
               *(obj[s] for s in items[name]),*link,'-o',output/filename)
    for name in DLLS:
        shutil.copyfile(libs/'bin'/name,output/name)
    return output
