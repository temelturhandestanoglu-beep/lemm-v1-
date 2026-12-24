"""yolstat.py : her surumun gercekten kosan yolu (bayraklar sabit: SDR, derinliksiz, stilsiz, guc 3,00) AMD'nin acik derleyicisinde"""
import subprocess,re,os,sys
K='/dev/shm/kar'; G='/home/claude/iz/bin/glslangValidator'; F='/home/claude/sade/kaynak/third_party/mochizuki/windows/shaders/renodx-fast'
os.chdir('/home/claude/hiz/rv')
o=268435456|64; m=1|8|128|524288|1048576|33554432
base={0:o|m|2|536870912,4:o|m,1:o|65536,7:o,2:o,6:o}
def derle(v,adim,slot,sade,ek,delta='1.0'):
    s=open(f'{K}/{v}/il.comp',encoding='utf-8').read()
    i=s.index('} pc;')+5; bas,son=s[:i],s[i:]
    son=re.sub(r'\bpc\.flags\b','%du'%(base[adim]|ek),son); son=re.sub(r'\bpc\.n\b','2u',son); son=re.sub(r'\bpc\.slot\b','%du'%slot,son); son=re.sub(r'\bpc\.strength_delta\b',delta,son)
    p=f'{K}/d.comp'; open(p,'w',encoding='utf-8').write(bas+son); q=f'{K}/d.spv'
    r=subprocess.run([G,'-V','--target-env','vulkan1.3','-I'+F]+(['-DLEMMY_SADE'] if sade else [])+[p,'-o',q],capture_output=True,text=True)
    if r.returncode: print(r.stdout[:600]); sys.exit(1)
    return q
def olc(q,adim,ad=None):
    e=dict(os.environ,RADV_DEBUG='nocache'+(',shaders' if ad else ''),RADV_FORCE_FAMILY='GFX1201',VK_DRIVER_FILES='/home/claude/hiz/rv/radeon.json')
    r=subprocess.run(['./rvstat',q,str(adim)],capture_output=True,text=True,env=e)
    if ad: open(f'{K}/{ad}.txt','w').write(r.stdout+r.stderr)
    d={}
    for l in r.stdout.split('\n'):
        if 'Inverse Throughput' in l:
            for x in l.split('|'):
                t=x.strip().rsplit(' ',1)
                if len(t)==2: d[t[0]]=t[1]
    return {k:int(d.get(k,0)) for k in ('Instructions','VALU','SALU','VMEM','Latency','Inverse Throughput','VGPRs','Subgroups per SIMD','LDS size')}
surum={'h33':[(0,1,12288),(6,1,12288),(4,1,12288),(2,1,12288),(1,1,12288)],'ilk':[(0,0,0),(4,0,0),(1,1,0)],'y1':[(0,0,0),(4,0,0),(7,1,0),(1,1,0)],'h29':[(0,1,12288),(6,1,12288),(4,1,12288),(2,1,12288),(1,1,12288)],'h32':[(0,1,12288),(6,1,12288),(4,1,12288),(2,1,12288),(1,1,12288)]}
for v in (sys.argv[1:] or surum):
    for adim,sade,ek in surum[v]:
        for slot in (0,1):
            r=olc(derle(v,adim,slot,sade,ek),adim,f'{v}-{adim}-{slot}')
            print(f'{v:4s} adim {adim} gecis {slot+1}: '+' '.join(f'{k}={x}' for k,x in r.items()),flush=True)
