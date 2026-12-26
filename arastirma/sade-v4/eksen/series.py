"""Generate an isolated replay of the pinned fixture with four research shaders per run."""
from pathlib import Path
import sys,hashlib
D=Path(__file__).resolve().parent
groups={'terms':('shader','glide onlya onlyx neither')}
groups['center']=('center','direct replica softcap flatcap')
groups['model']=('model','grain texture balance steady')
groups['flex']=('flex','equal bound disagree reserve')
groups['ridge']=('ridge','lightequal lightreserve prism shield')
def script(phase):
    gen,names=groups[phase]
    code=(D.parent/'omuz/run.sh').read_bytes()
    assert hashlib.sha256(code).hexdigest()=='7f2e06a70c6de62799faae675a801967486e77fbc7677064aa9c6f911f18a876'
    code=code.decode()
    s=code.index('here=')
    v=code.index('tmp=')
    code=code[:s]+'here=arastirma/sade-v4/omuz\n'+code[v:]
    code=code[:code.index('case ')]+f'gen=../eksen/{gen}\nmethods=({names})\n'+code[code.index('sha256sum '):]
    assert len(names.split())==4 and len(set(names.split()))==4
    return code
if __name__=='__main__':print(script(sys.argv[1]))
