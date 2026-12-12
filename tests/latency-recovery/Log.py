import csv
with open("XeFG-pressure.csv","w",newline="") as f:
    w=csv.writer(f)
    w.writerow(['side','hz','generation','id']+['t'+str(i) for i in range(32)]+['v'+str(i) for i in range(20)]+['drops'])
    def emit(side,g,i):
        values=[0]*20
        values[0]=1
        values[4]=2
        values[3]=1
        w.writerow([side,1000000,g,i]+[0]*32+values+[0])
    for i in range(5000):
        emit("proxy",1,i)
    for g in range(2,12):
        for n in range(512):
            emit("host",g,n)
        for n in range(512):
            emit("proxy",g,n)
    w.writerow(["truncated"])
