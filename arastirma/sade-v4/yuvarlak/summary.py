"""The report's compact tables, computed from the same underlying measures as the full tables."""
import math
from statistics import mean
from results import report,load,D
import records
pick='V3 round low37 spread limited ratio tracking layer comp bridge window guarded signedfix'.split()
s=report()
part=records.breakdown()
d=load('directional')
extra=load('extra')
sp=load('spectrum')
trans=load('transitions')
expo=load('exposure')
im=[v for q in load('still').values() for v in q.values()]
names=list(s['dark'])
def name(m):return 'V3' if m=='V3' else ('SignedFix' if m=='signedfix' else m.capitalize())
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
    make(['Sıcak','Soğuk','Parlak','56 çift','Ters yön','96 çift','160 çift','Son grupta gerileme'],
         pick,
         lambda m:[d['by_color'][z]['raw']['old'][names.index(m)] for z in ('warm','cold','bright')]+
                  [data(d,m,'old'),data(d,m,'overshoot'),data(extra,m,'old'),data(sp,m,'old'),str(sp['worse']['raw']['old'][names.index(m)])+'/160']),
    make(['Kalan iz RMS','İz değişimi','İz büyümesi','Üç geçişli hedef RMS','Hedef hatasının değişimi'],pick,
         lambda m:[trans['mean']['raw'][g][k][names.index(m)]for g,k in [('pair','rms'),('pair','step'),('pair','away'),('target','rms'),('target','step')]]),
    make(['N3 RMS','N1 RMS','N3 gerileme','Koyu renk gerileme','Yatay ayrıntı gerileme'],pick,
         lambda m:[nr(m,'N3'),nr(m,'N1'),str(sum(v[m]['worse'] for v in im))+'/384']+
                  [str(sum(v[m][k]>v['V3'][k]+1.e-10 for v in im))+'/12'for k in ('color','horizontal')])
]
tables+=[
    make(['İz RMS','İz artışı','Renk RMS','Adım RMS','Adım artışı','Kenar','İç yüzey'],pick,
         lambda m:[data(expo,m,'rms'),str(expo['worse']['raw']['rms'][names.index(m)])+'/96',data(expo,m,'color'),
                   data(expo,m,'step'),str(expo['worse']['raw']['step'][names.index(m)])+'/96',data(expo,m,'edge'),data(expo,m,'interior')])
]
hparts=records.hue()[1]
cdata=load('component')
ce=load('channel_exposure')
ct=load('channel_transitions')
rails=load('rails')['summary']
def band(m,k):
    return mean(row[k] for tag,row in hparts.items() if tag[-1]==m)
def bandcols(m):
    return [band(m,'inner_part'),band(m,'edge_part'),metric('hue','fluct',m),frac('hue','fluct',m),metric('hue','trail',m),frac('hue','trail',m)]
def probe(m):
    z=load('extremes')[m]
    return [z['black'],z['cross_gap'],z['clip_change'],z['white8'],z['turn']]
def channelrow(m):
    i=ce['names'].index(m)
    return [math.sqrt(mean(v[m]['N3']**2 for v in cdata['groups'].values())),
        str(sum(v[m]['worse'] for v in cdata['groups'].values()))+'/384',ce['mean']['raw']['rms'][i],
        str(ce['worse']['raw']['rms'][i])+'/96',ce['mean']['raw']['step'][i],
        str(ce['worse']['raw']['old'][i])+'/96',str(ce['worse']['raw']['overshoot'][i])+'/96',
        ct['mean']['raw']['pair']['step'][i]]
tables.insert(5,make(['İç katkı','Kenar katkısı','Dalgalanma','Dalgalanma arttı','İz','İz arttı'],list(s['hue']),bandcols))
tables.extend([
    make(['Siyaha ek','Yeşilde sıçrama','Geçmiş farkı','Beyaz RGB8','Ters tepki / 812'],['layer','bridge','guarded','signedfix'],probe),
    make(['Düz ±6','Düz ±24','Desteksiz ±16','Koyu renk','Gri ters adım'],['V3','layer','guarded','signedfix','channel','aligned','shoulder'],
      lambda m:[rails[k].get(m.lower(),{}).get('max_step','—')for k in ('steady6','steady24','unsupported16','shadow')]+[rails['grey'][m.lower()]['backsteps']]),
    make(['N3 RMS','Bölge gerilemesi','İz RMS','İz arttı','Adım RMS','Eski yöne arttı','Ters yöne arttı','Kamera adımı'],ce['names'],channelrow)])
def markdown(t):
    row=lambda a:'| '+' | '.join(a)+' |'
    return '\n'.join([row(t[0]),row(['---']+['---:']*(len(t[0])-1)),*[row(v) for v in t[1:]]])
if __name__=='__main__':
    for t in tables:print(markdown(t),'\n')
