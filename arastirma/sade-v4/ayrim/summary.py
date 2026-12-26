"""The report's compact tables, computed from the same underlying measures as the full tables."""
import math
from statistics import mean
from results import report,load,D
import records
pick=['V3','pulse4','dim','split','gentle','bothclean','even','round','calm9']
s=report()
part=records.breakdown()
d=load('directional')
extra=load('extra')
sp=load('spectrum')
trans=load('transitions')
im=[v for q in load('still').values() for v in q.values()]
names=list(s['dark'])
def name(m):return 'V3' if m=='V3' else m.capitalize()
def fmt(v):return f'{v:.4f}'.replace('.',',')
def metric(g,k,m):return s[g][m][k]['avg']
def frac(g,k,m):
    z=s[g][m][k]
    return str(z['V3']['worse'])+'/'+str(z['n'])
def make(head,methods,func):
    return [['Yöntem']+head]+[[name(m)]+[fmt(v) if isinstance(v,float) else str(v) for v in func(m)] for m in methods]
def contribution(m,k):return mean(z[k] for key,z in part.items() if key[-1]==m)
def nr(m,k):return math.sqrt(mean(v[m][k]**2 for v in im))
def data(z,i,k):return z['mean']['raw'][k][names.index(i)]
tables=[
    make(['Düz iz','Dalgalanma','İç katkı','Kenar katkısı','Dalgalanma arttı','Dokuda iz','Dokuda değişim'],pick,lambda m:[
         metric('dark','trail',m),metric('dark','fluct',m),contribution(m,'inner_part'),contribution(m,'edge_part'),frac('dark','fluct',m),
         metric('dark_walk','first6',m),metric('dark_walk','temporal',m)]),
    make(['İlk kare','İkinci kare','Altı kare','Gerileme','Parlama 5 · üçüncü kare','Ayrı test · ikinci kare'],pick,
         lambda m:[metric('light18','age1',m),metric('light18','age2',m),metric('light18','first6',m),frac('light18','first6',m),
                   metric('flash5','age3',m),metric('effects','near2',m)]),
    make(['Sıcak','Soğuk','Parlak','56 çift','Ters yön','96 çift','160 yeni çift','Son grupta gerileme'],
         ['V3','pulse4','timing','split','gentle','direct','dim','calm9'],
         lambda m:[d['by_color'][z]['raw']['old'][names.index(m)] for z in ('warm','cold','bright')]+
                  [data(d,m,'old'),data(d,m,'overshoot'),data(extra,m,'old'),data(sp,m,'old'),str(sp['worse']['raw']['old'][names.index(m)])+'/160']),
    make(['Kalan iz RMS','İz değişimi','İz büyümesi','Üç geçişli hedef RMS','Hedef hatasının değişimi'],['V3','pulse4','dim','split','gentle','direct','calm9'],
         lambda m:[trans['mean']['raw'][g][k][names.index(m)]for g,k in [('pair','rms'),('pair','step'),('pair','away'),('target','rms'),('target','step')]]),
    make(['N3 RMS','N1 RMS','N3 gerileme','Koyu renk gerileme','Yatay ayrıntı gerileme'],pick,
         lambda m:[nr(m,'N3'),nr(m,'N1'),str(sum(v[m]['worse'] for v in im))+'/384']+
                  [str(sum(v[m][k]>v['V3'][k]+1.e-10 for v in im))+'/12'for k in ('color','horizontal')])
]
def markdown(t):
    row=lambda a:'| '+' | '.join(a)+' |'
    return '\n'.join([row(t[0]),row(['---']+['---:']*(len(t[0])-1)),*[row(v) for v in t[1:]]])
if __name__=='__main__':
    for t in tables:print(markdown(t),'\n')
