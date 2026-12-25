"""ozet_yaz.py : il.comp'un guncel ozetlerini renodx217.py'ye ve delta219.tsv'ye yazar"""
import subprocess,re
from hashlib import sha256
from pathlib import Path
R=Path('/home/claude/sade/kaynak'); F=R/'third_party/mochizuki/windows/shaders/renodx-fast'; g=subprocess.check_output(['bash','-c','. /home/claude/hiz/ortam.sh; command -v glslangValidator'],text=True).strip()
P=R/'tools/renodx217.py'; t=P.read_text(encoding='utf8'); new={}
for n,d in (('il_sade',['-DLEMMY_SADE']),('il_sade_ga',['-DLEMMY_SADE','-DNR_STYLE_GRADE_CLOSED'])):
    subprocess.run([g,'-V','--target-env','vulkan1.3',*d,'-I'+str(F),str(F/'il.comp'),'-o','/dev/shm/x.spv'],check=True,stdout=subprocess.DEVNULL); new[n]=sha256(Path('/dev/shm/x.spv').read_bytes()).hexdigest()
src=sha256((F/'il.comp').read_bytes()).hexdigest(); t,c=re.subn(r"('renodx-fast/il\.comp': ')[0-9a-f]{64}",r"\g<1>"+src,t); assert c==1
i=t.index('GIVEN = {'); a,b=t[:i],t[i:]
for n,h in new.items(): b,c=re.subn(r"(renodx_"+n+r"\.spv': ')[0-9a-f]{64}",r"\g<1>"+h,b); assert c==1
P.write_text(a+b,encoding='utf8',newline=''); d=R/'tests/lemmylevni2/delta219.tsv'; s=d.read_text()
for n,h in new.items(): s,c=re.subn(r"~\t[0-9a-f]{64}(\t\S*renodx_"+n+r"\.spv)",'~\t'+h+r"\1",s); assert c==1
d.write_text(s); print('il.comp',src[:16],{k:v[:16] for k,v in new.items()})
