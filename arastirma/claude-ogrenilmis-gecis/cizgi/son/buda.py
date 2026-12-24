"""buda.py KAYNAK CIKTI : golgelendiriciden, iki derlemenin baytlarini degistirmeyen ust duzey islevleri (ve ustlerindeki aciklamayi) cikarir"""
import re,subprocess,sys,hashlib,os
F='/home/claude/sade/kaynak/third_party/mochizuki/windows/shaders/renodx-fast'; src,cik=sys.argv[1:3]
IS=('944dcf70c381da5c1765b2d6405aab89795aece0afb9c6917f26d9642304aa9d','36eef1243fd8d22043affb33f136cd26aa1d888da1a84d7b6456f3185aa43a9e')
def ayni(t):
    p=F+'/_buda.comp'; open(p,'w',encoding='utf-8').write(t)
    try:
        for d,h in zip(([],['-DNR_STYLE_GRADE_CLOSED']),IS):
            r=subprocess.run(['glslangValidator','-V','--target-env','vulkan1.3',*d,'-I'+F,p,'-o','/dev/shm/_buda.spv'],capture_output=True)
            if r.returncode or hashlib.sha256(open('/dev/shm/_buda.spv','rb').read()).hexdigest()!=h: return False
        return True
    finally: os.remove(p)
L=open(src,encoding='utf-8').read().splitlines(True); assert ayni(''.join(L))
def bloklar(L):
    out=[]; i=0
    while i<len(L):
        m=re.match(r'^(?:const )?[a-z][a-z0-9_]* [A-Za-z0-9_]+\(.*',L[i])
        if m and not L[i].startswith(('layout','struct','shared')):
            j=i; d=0; ac=False
            while j<len(L):
                q=re.sub(r'//.*','',L[j]); d+=q.count('{')-q.count('}'); ac|='{' in q
                if ac and d==0: break
                if not ac and ';' in q: break
                j+=1
            k=i
            while k>0 and L[k-1].startswith('//'): k-=1
            out.append((k,i,j+1)); i=j+1
        else: i+=1
    return out
n0=len(L); tur=0
while True:
    tur+=1; cikti=0
    for k,i,j in reversed(bloklar(L)):
        if 'void main' in L[i]: continue
        ad=re.match(r'^(?:const )?[a-z][a-z0-9_]* ([A-Za-z0-9_]+)\(',L[i]).group(1)
        kalan=''.join(L[:i]+L[j:])
        if re.search(r'\b'+ad+r'\b',re.sub(r'//.*','',kalan)): continue      # hala cagriliyor
        t=L[:k]+L[j:]
        if ayni(''.join(t)): L=t; cikti+=1; print('cikti',ad,j-k,'satir',flush=True)
    if not cikti: break
open(cik,'w',encoding='utf-8').write(''.join(L)); print(n0,'->',len(L),'tur',tur)
