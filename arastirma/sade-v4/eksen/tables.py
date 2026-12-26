"""Reproducible Turkish tables, shared by the markdown and offline report."""
from decision import *
from verify import D,E
def num(x):
    if type(x)==float:return (f'{x:.4f}' if abs(x)>=.0001 or x==0 else f'{x:.8f}').replace('.',',')
    return str(x)
def label(m):
    return dict(lightreserve='LightReserve',lightequal='LightEqual',onlya='OnlyA',onlyx='OnlyX',flatcap='FlatCap',softcap='SoftCap').get(m,m.capitalize())
def tab(cols,fn,keys=names):
    return [['Yöntem',*cols.split('|')]]+[[label(m),*map(num,fn(m,names.index(m)))] for m in keys]
def md(t,subset=None):
    def row(a):return '| '+' | '.join(a)+' |'
    u=t[1:] if subset is None else [next(r for r in t[1:] if r[0]==label(m))for m in subset]
    return '\n'.join([row(t[0]),row(['---']+['---:']*(len(t[0])-1)),*[row(v)for v in u]])
def stroke(m,i):
    a=wire(i);b=wire(i,'normal','empty')
    return [*a['step'],a['bad'],a['new'],b['new']]
def still(m,i):
    a=tiles()
    return [scalar(a,m,k)for k in ('N3','dark','color','horizontal')]+[str(sum(r[m]['worse']for r in a))+'/288']+[str(higher(a,m,k))+'/9'for k in ('color','horizontal')]
def compact(m,i):
    a=wire(i);b=wire(i,'normal','empty')
    return [a['bad'],a['new'],b['bad'],b['new'],wire(i,'isolated')['new'],wire(i,'isolated','empty')['new']]
def tones(m,i):
    z=get('toneprobe')['groups']
    val=lambda x:sum(z[k+'/all']['fp16_rgb8'][x]['changed'][i] for k in ('single','double'))
    return [val('hue'),val('empty')]+[get('terrain')['groups'][k]['fp16_rgb8']['empty']['new_over1'][i] for k in ('0/3','8/2','16/2','32/2')]
def vulkan(spec):
    out=[]
    for m in names:
        cols=[]
        for group,k in spec:
            z=get('scores')[group][m][k]
            cols.extend((num(z['avg']),str(z['V3']['worse'])+'/'+str(z['n'])))
        out.append(cols)
    return out
def live(header,spec):
    rows=vulkan(spec)
    return tab('|'.join(s+'|Daha kötü' for s in header.split('|')),lambda m,i:rows[i])
def lead():
    return {
    'Çizgi geçerken renk adımı':tab('Dikey iç|Dikey kenar|Yatay iç|Yatay kenar|Çapraz iç|Çapraz kenar|Kötü koşul|Yeni adım|Boşta yeni',stroke),
    'Renk değişimi ve çizgisiz yüzey':tab('Renk kötü /192|Yeni /18.432|Boş kötü /192|Yeni /36.864|Yalıtılmış renk|Yalıtılmış boş',compact),
    'Sabit merkez ve değişen komşu':tab('Renk /14.016|Boş /28.032|Düz üç /3.460|Doku 8 /14.016|Doku 16 /10.456|Doku 32 /5.750',tones),
    'Katsayı hesabından ayrılan bölgeler':tab('N3 RMS|Koyu RMS|Koyu renk|Yatay fark|Kötü bölge|Renk arttı|Yatay arttı',still),
    'Koyu duvar ve hareket':live('Düz iz|Düz değişim|Renkli iz|Renkli değişim',[('dark','trail'),('dark','fluct'),('hue','trail'),('hue','fluct')]),
    'Dokulu yüzey ve ışık':live('Dokuda iz|Dokuda değişim|Işık 6 kare|Parlama 3. kare',[('dark_walk','first6'),('dark_walk','temporal'),('light18','first6'),('flash5','age3')]),
    'Uzun akışta hata':tab('Duruş|Hareket|Frenleme|B bölgesi|A bölgesi|Parlama',lambda m,i:[get('continuous')['mean'][s][i]for s in ('rest','moving','brake','B_affected','A_affected','flash')]),
    'Shader komut sayıları':tab('Okuma|Yazma|Bariyer|Matematik|Dal|Toplam',lambda m,i:[get('cost')[m.lower()]['perf'][k] for k in ('image_reads','image_writes','barriers','math','branches','total')])}
def extras():
    out={}
    for subset,caption in [('fit','Katsayı hesabında kullanılan 96 bölge'),('all','Aynı sahnedeki 384 bölgenin tamamı')]:
        out[caption]=tab('N3|Koyu|Renk|Yatay|Kenar|Kötü bölge',lambda m,i:[scalar(tiles(subset),m,k)for k in ('N3','dark','color','horizontal','edge')]+[sum(r[m]['worse']for r in tiles(subset))])
    for key,h in [('pan','Kamera'),('effects','Yerel efektler'),('dark_walk','Doku'),('hue','Eş parlaklık'),('dark','Düz koyu'),('light18','Işık'),('flash5','Kısa parlama'),('spill','Hata yayılımı')]:
        z=get('scores')[key]
        cols=list(z['V3'])
        out['Vulkan · '+h+' · tüm ortalamalar']=tab('|'.join(cols),lambda m,i:[z[m][k]['avg']for k in cols])
    for key,h in [('dark','Düz'),('hue','Renk şeritli')]:
        z=get('moves')[key]
        out[h+' · değişimin bileşenleri']=tab('Büyüme|Sönme|Ters yön|İç katkı|Kenar katkısı',lambda m,i:[z[m][s]['avg']for s in ('growth','decay','flip','inner_part','edge_part')])
    for key,h in [('exposure','Yeni açılan yüzey'),('spectrum','Renk sıçraması')]:
        z=get(key)
        out[h+' · V3’ü aşan koşullar / '+str(z['n'])]=tab('İz RMS|Renk|Eski yöne|Ters yöne|Büyüme',lambda m,i:[z['worse']['raw'][k][i] for k in ('rms','color','old','overshoot','away')])
    for k,title in [('pair','İki geçmiş'),('target','Hedefle fark')]:
        a=get('transitions')['mean']['raw'][k]
        cols=[s for s in ('rms','color','step','away','overshoot','back')if s in a]
        out[title+' · hareketli yüzey']=tab('|'.join(cols),lambda m,i:[a[c][i] for c in cols])
    for k,title in [('colour_stress','Renk ve hareket'),('noise','Gürültü'),('flicker','Kamera ve titreme'),('realtex','Dış dokular')]:
        z=get(k)['mean']
        def row(m,i):
            return [(r['three']if 'three'in r else (r['paired'] if 'paired'in r else r))['step'][i] for r in z.values()]
        out[title+' · adım']=tab('|'.join(z),row)
    for s,h in zip(suites,('Dikey','Yatay','Çapraz')):
        for mode,mh in (('normal','Normal'),('isolated','Yalıtılmış')):
            out[h+' · '+mh+' · yeni adımlar']=tab('Renk iç|Renk kenar|Boş iç|Boş kenar',lambda m,i:[fields(s,r,mode,f)['new_over1'][i] for f in ('hue','empty')for r in regions])
    return out
