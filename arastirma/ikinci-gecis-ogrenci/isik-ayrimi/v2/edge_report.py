from stats import *
def main():
    d=[]
    out='# İnce kenar tanısı\n\nBu tanı, ana sınav açıldıktan sonra yapıldı. Tüm puanları daha önce görülen görüntülerde yeniden hesaplanan tek bir uzamsal kuraldır. Yeni sınav başarısı olarak kullanılamaz.\n\n'
    out+='[Kod](edge.py) Sade ile Komşu 2 arasındaki düzeltme farkına 3×3 ağırlıklı ortalama uygular. Çevrede açılan alan desteği yarıyı geçmezse Sade korunur. Dışarıdaki piksellere düzeltme taşınmaz. Yöntem yalnızca ekran hesabında ve NumPy ile denendi.\n\n'
    for g,label in [('test','60–67, aynı sekiz sahne'),('dev','Önceki 18'),('stress','Hareket hatalı dört koşu')]:
        old=read(V/(g+'.csv'))
        refs=[v for v in old if v['method']=='Sade']
        check=[]
        new=[]
        for k,case in sorted(set((v['scene'],v['case'])for v in refs)):
            f=V/'rows'/f'edge{case}{k}.csv'
            if '--collect' in sys.argv:
                rows=read(f)
                for r in rows:
                    assert r['method'] in ('Sade','Edge')
                    if r['method']=='Sade':
                        z=next(v for v in refs if v['scene']==r['scene'] and v['phase']==r['phase'])
                        for key in ('dir_early','err','edge','strength_early','inv_early'):assert abs(float(z[key])-float(r[key]))<1e-7
                    else:new.append(r)
        if '--collect' in sys.argv:d.extend(new)
        else:new=[z for z in read(V/'edge.csv') if (z['scene'],z['case']) in {(v['scene'],v['case'])for v in refs}]
        assert len(new)==len(refs)
        sub=old+new
        out+='## '+label+'\n\n'
        out+=table(['Yöntem','Eski renk 1–2','Ters renk 1–2','Şiddet 1–2','Tam kare','Renk','Oynama','Kenar'],[[name]+[value(sub,m,key)for key in ['dir_early','inv_early','strength_early','err','chroma','flick','edge']]for m,name in [('Sade','Sade'),('V2','Komşu 2'),('Edge','Kenar koruma')]])
        if g=='test':
            out+=table(['Sahne','Sade kenar','V2 kenar','Koruma kenar','Sade şiddet','V2 şiddet','Koruma şiddet'],[[k]+[value(sub,m,key,k)for key in ('edge','strength_early')for m in ['Sade','V2','Edge']] for k in range(60,68)])
    if '--collect' in sys.argv:
        with (V/'edge.csv').open('w') as f:
            w=csv.DictWriter(f,fieldnames=d[0],lineterminator='\n');w.writeheader()
            w.writerows([{k:val if k in ('case','method') else format(float(val),'.11g') for k,val in z.items()}for z in d])
    if '--verify' in sys.argv:assert (V/'KENAR.md').read_text()==out
    else:(V/'KENAR.md').write_text(out)
if __name__=='__main__':main()
