"""Exercise offline selection logic with the HTML's options and Node. No visual rendering."""
from xml.etree import ElementTree as ET
import re
from pathlib import Path
import json,subprocess,sys
src=Path(sys.argv[1]).read_text()
script=src.split('<script>')[1].split('</script>')[0]
markup=re.sub(r'<meta[^>]+>','',src.split('<script>')[0]+'</body></html>')
markup=markup.replace('<!doctype html>','').replace('<br>','<br/>').replace(' hidden>', ' hidden="hidden">')
doc=ET.fromstring(markup)
assert '%%' not in src and 'NaN' not in src and 'undefined' not in src
assert len(doc.findall('.//details/summary'))==1 and all(x.get('href','').startswith('https://') for x in doc.iter('a'))
assert all(len(tr)==len(t.find('thead/tr')) for t in doc.iter('table') for tr in t.iter('tr'))
groups=[]
for sel,block,n in zip(doc.iter('select'),doc.findall('.//div[@class="view"]'),[6,11],strict=True):
    articles=block.findall('article')
    assert len(articles)==len(sel.findall('option'))==n
    assert [('hidden' in x.attrib) for x in articles]==[False]+[True]*(n-1)
    groups.append(dict(selectedIndex=0,nextElementSibling=dict(children=[dict(hidden=True) for t in articles])))
assert '0,9103' in src and '4,9249' in src and '0,5654' in src
code='''const assert=require('node:assert/strict'), selects='''+json.dumps(groups)+''';
const document={querySelectorAll:s=>selects};
'''+script+'''
for (const s of selects) {
  const panels=s.nextElementSibling.children;
  for (const i of panels.keys()) {
    s.selectedIndex=i;
    pick(s);
    panels.forEach((p,j)=>assert.equal(p.hidden,i!==j));
  }
}
console.log("17 option states verified");
'''
subprocess.run(['node','-e',code],check=True)
print(len(doc.findall('.//table')),'tables validated')
