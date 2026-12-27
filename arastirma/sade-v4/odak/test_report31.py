import csv,io,unittest
from html.parser import HTMLParser
import report31 as p

class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.group=[]
        self.inbody=False
        self.summ=0
    def handle_starttag(self,k,attrs):
        if k=='tbody':
            self.group.append(0)
            self.inbody=True
        if k=='tr' and self.inbody:self.group[-1]+=1
        if k=='summary':self.summ+=1
    def handle_endtag(self,k):
        if k=='tbody':self.inbody=False

class Export(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.doc,cls.rows=p.load()
    def test_html(self):
        html=p.render(self.doc,self.rows)
        t=Markup()
        t.feed(html)
        t.close()
        self.assertEqual(t.summ,5)
        self.assertEqual(t.group,[4,6,8,12,16,8,8,4])
        self.assertIn('17.346',html)
        self.assertIn('%70,82',html)
    def test_csv(self):
        header,*rows=csv.reader(io.StringIO(p.export(self.rows)),delimiter=';')
        self.assertEqual(len(rows),52)
        self.assertEqual(len(set(tuple(r[:3])for r in rows)),52)
        self.assertTrue(all(len(r)==len(header)==21 for r in rows))
        self.assertEqual([sum(int(r[i])for r in rows)for i in [header.index(k)for k in ('Merkez','Geçiş','Daha iyi','Eşit','Daha kötü','Yeni renk adımı','Taşma işareti')]],
                         [613080,3065400,1320160,1468054,277186,17346,5723])
        self.assertEqual([sum(r[j]=='Var'for r in rows)for j in (18,19,20)],[52,52,40])

if __name__=='__main__':unittest.main()
