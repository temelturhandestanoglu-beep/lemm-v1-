"""menu_denetim.py : menude degistirilen her ayar kaydediliyor ve geri okunuyor mu"""
import re
R='/home/claude/sade/kaynak/OptiScaler/'; t=lambda p:open(R+p,encoding='utf-8-sig').read()
cfg,h,menu=t('Config.cpp'),t('Config.h'),t('menu/menu_common.cpp')
alan=set(re.findall(r'CustomOptional<[^;]*?>\s+(\w+)\s*(?:\{|;|=)',h)); print('alan',len(alan))
kaydet=cfg[cfg.index('bool Config::SaveIni'):]; yaz=set(re.findall(r'Instance\(\)\s*->\s*(\w+)',kaydet)); oku=set(re.findall(r'(\w+)\s*\.\s*set_from_config',cfg))
inc=t('dlssnr/backend/MochizukiRenoKeys.inc'); tab=set(re.findall(r'^MZR_[FUB]\((\w+)',inc,re.M)); print('tablo',len(tab), inc[:300].replace('\n',' | '))
P=set(); 
for m in re.finditer(r'(?:Config::Instance\(\)|config|cfg)\s*(?:->|\.)\s*(\w+)\s*(=(?!=)|\.\s*set_|\.\s*reset\(\))',menu): P.add(m[1])
for m in re.finditer(r'&\s*(?:Config::Instance\(\)|config|cfg)\s*(?:->|\.)\s*(\w+)',menu): P.add(m[1])
P&=alan; print('menude degisen',len(P))
print('kaydedilmeyen:',sorted(P-yaz)); print('okunmayan:',sorted(P-oku))
print('alan olup hic okunmayan/yazilmayan:',sorted(alan-yaz-oku-tab)[:80])
print('okunup yazilmayan:',sorted((oku&alan)-yaz-tab)); print('yazilip okunmayan:',sorted((yaz&alan)-oku-tab))
