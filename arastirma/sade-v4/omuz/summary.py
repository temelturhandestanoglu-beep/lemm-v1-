"""Compute all decision tables from parsed results, prior to rendering."""
from results import D,load,report
from statistics import mean
from math import sqrt
stats=report()
moves=load('moves')
names=list(stats['dark'])
still=[t for group in load('still').values() for t in group.values()]
wire=load('filament')['groups']
seq=load('transitions')
exp=load('exposure')
def val(x):
    return f'{x:.4f}'.replace('.',',') if isinstance(x,float) else str(x)
def make(header,methods,fn):
    return [['Yöntem']+header]+[[m if m=='V3' else m.capitalize(),*map(val,fn(m))]for m in methods]
def avg(m,k,c):return stats[k][m][c]['avg']
def worse(m,k,c):
    t=stats[k][m][c];return f"{t['V3']['worse']}/{t['n']}"
def step(m,k,region='hue'):return moves[region][m][k]['avg']
def row(m,k):return sqrt(mean(t[m][k]**2 for t in still))
def wp(m,l,r,c):return wire[l+'/'+r]['fp16_rgb8']['hue'][c][names.index(m)]
def xp(m,k):return exp['mean']['raw'][k][names.index(m)]
def xpbad(m,k):return str(exp['worse']['raw'][k][names.index(m)])+'/96'
def tp(m,k):return seq['mean']['raw']['pair'][k][names.index(m)]
def tbad(m,k):
    vals=[v['raw']['pair'][k]for t in seq['cases'].values()for v in t.values()]
    return str(sum(a[names.index(m)]>a[0]+1e-10 for a in vals))+'/36'
def markdown(t):
    row=lambda a:'| '+' | '.join(a)+' |'
    return '\n'.join([row(t[0]),row(['---']+['---:']*(len(t[0])-1)),*[row(v) for v in t[1:]]])
focus='V3 guarded shoulder glide broad taper woven slope relative closer gentle gentlenear'.split()
spat='V3 shoulder glide nodetail editonly inputonly support bandpass linked broad woven slope relative closer'.split()
illum='V3 shoulder bothwin bonly bstrong bscale bwide glide relative gentle'.split()
tables=[
    make(['İz','İz arttı','Dalgalanma','Dalgalanma arttı','İç katkı','Kenar katkısı'],focus,lambda m:[
        avg(m,'hue','trail'),worse(m,'hue','trail'),avg(m,'hue','fluct'),worse(m,'hue','fluct'),step(m,'inner_part'),step(m,'edge_part')]),
    make(['Büyüme','Sönme','Yön değişimi','Toplam','Büyüme arttı','Yön farkı arttı'],spat,lambda m:[
        step(m,'growth'),step(m,'decay'),step(m,'flip'),avg(m,'hue','fluct'),
        str(moves['hue'][m]['growth']['worse'])+'/8',str(moves['hue'][m]['flip']['worse'])+'/8']),
    make(['Düz iz','Düz dalgalanma','Dokuda iz','Dokuda değişim','Değişim arttı','Kamera hareketi','Durma'],focus,lambda m:[
        avg(m,'dark','trail'),avg(m,'dark','fluct'),avg(m,'dark_walk','first6'),avg(m,'dark_walk','temporal'),worse(m,'dark_walk','temporal'),avg(m,'pan','temporal'),avg(m,'pan','stop')]),
    make(['İlk kare','İkinci kare','Altı kare','Altı kare arttı','Parlama 5 · üçüncü','Üçüncü arttı','Diğer efekt · ikinci'],illum,lambda m:[
        avg(m,'light18','age1'),avg(m,'light18','age2'),avg(m,'light18','first6'),worse(m,'light18','first6'),f"{avg(m,'flash5','age3'):.7f}".replace('.',','),worse(m,'flash5','age3'),avg(m,'effects','near2')]),
    make(['Normal iç','Normal kenar','Yalıtılmış iç','Yalıtılmış kenar','Yeni adım iç','Yeni adım kenar'],spat,lambda m:[
        wp(m,'normal','inside','step'),wp(m,'normal','edge','step'),wp(m,'isolated','inside','step'),wp(m,'isolated','edge','step'),
        wp(m,'isolated','inside','new_over1'),wp(m,'isolated','edge','new_over1')]),
    make(['N3 RMS','Koyu RMS','Koyu renk','Yatay fark','Kötü bölge','Renk arttı','Yatay arttı'],spat,lambda m:[
        row(m,'N3'),row(m,'dark'),row(m,'color'),row(m,'horizontal'),str(sum(t[m]['worse']for t in still))+'/384',
        *[str(sum(t[m][k]>t['V3'][k]+1.e-10 for t in still))+'/12'for k in ('color','horizontal')]]),
    make(['Açılma RMS','İz arttı','Adım RMS','Eski yöne arttı','Ters yöne arttı','Hareket RMS','Hareket arttı'],focus,lambda m:[
        xp(m,'rms'),xpbad(m,'rms'),xp(m,'step'),xpbad(m,'old'),xpbad(m,'overshoot'),tp(m,'rms'),tbad(m,'rms')])]
taps=load('taps_wire')
cross=load('taps_transverse')
tt=load('taps_still')
hz=load('transverse')
def horizontal(m):
    i=names.index(m)
    return [hz['groups'][k]['fp16_rgb8']['hue']['step'][i]for k in ('normal/inside','normal/edge','isolated/inside','isolated/edge')]+[hz['groups'][k]['fp16_rgb8']['hue']['new_over1'][i]for k in ('normal/inside','normal/edge')]
def per_neighbor(m):
    i=taps['names'].index(m)
    return [sqrt(mean(v[m]['N3']**2 for v in tt.values())),str(sum(v[m]['horizontal']>v['V3']['horizontal']+1.e-10 for v in tt.values()))+'/12']+[rec['groups'][mode+'/inside']['fp16_rgb8']['hue']['step'][i]for rec in (taps,cross)for mode in ('normal','isolated')]
tables.extend([
    make(['Normal iç','Normal kenar','Yalıtılmış iç','Yalıtılmış kenar','Normal yeni adım iç','Normal yeni adım kenar'],focus,horizontal),
    make(['N3 RMS','Yatay hata arttı','Dikey normal','Dikey yalıtılmış','Yatay normal','Yatay yalıtılmış'],taps['names'],per_neighbor)])
if __name__=='__main__':
    for t in tables:print(markdown(t),'\n')
