"""Check decoding, transport and maps with tiny synthetic pixels, without a browser."""
from pathlib import Path
import json,shutil,subprocess,unittest
import numpy as np
from screen import review

DOM="""
const nodes={};
class Canvas {
    constructor(){
        this.width=this.height=1;
        this.value="1";this.children=[];
        this.cx=new Proxy({
            createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),
            drawImage:c=>this.last=c.cx.pic,
            putImageData:p=>{this.cx.pic=p.data}
        },{get:(o,k)=>o[k]||(()=>{})})
    }
    getContext(){return this.cx}
    add(y){this.children.push(y)}
    appendChild(y){this.add(y)}
}
const document={getElementById:k=>nodes[k]??=new Canvas(),createElement:k=>new Canvas()};
class Option{constructor(text,value){this.text=text;this.value=value}}
document.getElementById("data").textContent=JSON.stringify(sample);
document.getElementById("mode").value="rgb";
"""

TEST="""
(async()=>{
  await render();
  const check=(v,name)=>{if(!v)throw Error('viewer '+name)};
  check(el('A').last[0]===0 && el('B').last[0]===255,'original');
  for(const mode of ['err','diff','gain','select','gate','pos','neg']){
    el('mode').value=mode;await render();
    check(el('A').last.length===24,'shape');
    if(mode==='pos')check(el('B').last[0]>0,'positive');
    if(mode==='neg')check(el('B').last[6]>0,'negative');
  }
  el('right').value='R';await render();check(el('lb').textContent==='Kayıt yok','Silver');
  el('zoom').value='2';await render();check(crop[2]===1.5,'zoom');
  el('next').onclick();await render();
  check(el('frame').textContent.includes('kare 1'),'synchrony');
})().catch(e=>{console.error(e);process.exitCode=1})
"""


@unittest.skipUnless(shutil.which('node'),'requires Node 20+')
class Script(unittest.TestCase):
    def test_maps(self):
        html=Path(__file__).with_name('review.html').read_text()
        script=html.split('<script>')[1].split('</script>')[0]
        rgb=np.zeros((2,3,3),'u1')
        trace=review.pack(np.array([.1,-.1,.1,.2,0,np.nan],'<f4'))
        data=dict(frames=[dict(w=3,h=2,level='l',mode='physical',play=i,tick=i,
             views=dict(X=review.pack(rgb),Y=review.pack(rgb+255),mean=review.pack(rgb+5)),
             maps=dict(X=trace,Y=trace),gate=review.pack(np.zeros((2,3),'<f4')),
             target=review.pack(rgb.astype('<f4'))) for i in (0,1)],label='toy',model='toy',
             labels=dict(best=0,middle=0,worst=1,turn=None,disputed=None))
        source='const sample='+json.dumps(data)+';\n'+DOM+script+TEST
        subprocess.run(['node','-'],input=source,text=True,timeout=10,check=True)


if __name__=='__main__':unittest.main()
