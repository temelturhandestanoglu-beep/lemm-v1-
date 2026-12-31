import json,hashlib,sys,subprocess
from pathlib import Path
s=hashlib.sha256(Path('models/s32.g2').read_bytes()).hexdigest()
def check(data):
 assert data['model']==s and data['max_screen']==0 and data['count']>=63,(s,data)
p=subprocess.run([sys.executable,'g2.py','play','--model','s32','--virtual','--offline'],capture_output=True,text=True,check=True)
v=json.loads(p.stdout[p.stdout.index('\n')+1:])
print(v)
check(v)
