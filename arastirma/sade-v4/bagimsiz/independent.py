from pathlib import Path
import sys
def validate(src):
    marker='// V4_ROUTE'
    assert src.count(marker)==1,'independent output missing'
    route=src.split(marker,1)[1].split('// END_ROUTE',1)[0]
    assert route.strip()=='if (pc.strength_delta > 0.0) { o = v4_picture(b.rgb,first,o); }'
    body=src.split('vec3 v4_picture(',1)[1].split('// END_PICTURE',1)[0]
    for word in ['pair_strength','pair_boost','detail_here','v3','_extra','wall_here','imageLoad','imageStore','more','g_answer']:
        assert word not in body,word
    assert 'return ' in body and 'V4_ROUTE' not in body
if __name__=='__main__':validate(Path(sys.argv[1]).read_text())
