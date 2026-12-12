import csv
with open('XeFG-test.csv','w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['side','hz','generation','id']+['t'+str(i) for i in range(32)]+['v'+str(i) for i in range(20)]+['drops'])
    for mode in [1,3,5]:
        for n in [1,2,3]:
            for side in ['proxy','host']:
                t=[0]*32
                v=[0]*20
                v[0]=mode
                if side=='host':
                    v[4]=2
                    v[5]=6123
                    v[18]=int(n==2)
                    t[27]=int(mode==5)
                    t[23],t[24]=5000,5000+n*1234
                else:
                    v[3]=1
                    v[9]=int(mode==3)
                    t[3],t[4]=100,900
                w.writerow([side,1000000,mode,n]+t+v+[0])
    w.writerow(['truncated'])
