import os,tempfile,random,re,unittest
from unittest.mock import patch
tmp=tempfile.TemporaryDirectory()
os.environ.pop('DATABASE_URL',None)
os.environ.update(STUDY_DB=tmp.name+'/trial.sqlite',STUDY_MODE='demo',ADMIN_PASSWORD='test',SMTP_HOST='mock')
from app import app,sql
from methods import *
app.testing=True
class Test(unittest.TestCase):
 def setUp(self):
    self.c=app.test_client()
    self.c.get('/')
 def post(self,path,**data):
    with self.c.session_transaction() as s:data['csrf']=s['csrf']
    return self.c.post(path,data=data)
 def start(self):
    res=self.post('/start',age=21,course='М1',accept='1',direction='Экономика',work='Не работаю',family='В браке',gender='Ж',child_count=0)
    return re.search(r'[A-F0-9]{4}(?:-[A-F0-9]{4}){4}',res.text)[0]
 def test_demographics(self):
    from app import WORK,FAMILY
    data=dict(age=22,course='Б4',accept='1',direction='Менеджмент',work=WORK[1],family=FAMILY[1],gender='М')
    self.assertEqual(self.post('/start',**data,child_count=-1).status_code,400)
    for count in (0,2):
        self.c.get("/")
        self.assertEqual(self.post('/start',**data,child_count=count).status_code,200)
        with self.c.session_transaction() as sess:pid=sess['id']
        with app.app_context():
            profile=json.loads(sql('SELECT profile FROM people WHERE id=?',pid).fetchone()[0])
            self.assertEqual(profile['child_count'],count)
            self.assertEqual(profile['children'],'Да' if count else 'Нет')
            self.assertEqual(profile['work'],WORK[1])
        self.post('/delete',confirm='yes')
 def test_single_pages(self):
    self.assertEqual(len(PAGES),9)
    self.assertEqual([len(x) for _,x in PAGES],[1,34,12,84,10,6,30,1,18])
    code=self.start()
    with self.c.session_transaction() as sess:pid=sess['id']
    with app.app_context():
        sql('UPDATE people SET page=18,answers=? WHERE id=?',json.dumps({key(3,j):'3' for j in range(57)}),pid)
        from flask import g
        g.db.commit()
    self.assertTrue(self.post('/resume',code=code).location.endswith('#item-58'))
    self.assertEqual(self.c.get('/study').text.count('<fieldset'),84)
    self.post('/delete',confirm='yes')
 def test_limits(self):
    a={key(i,j):'1' for i,b in enumerate(BANK) for j in range(len(b))}
    a.update(q0_1='34251607',q7_1='100')
    for name in SCALES:
        i,ns,_,_=SCALES[name]
        for j in ns:a[key(i,abs(j)-1)]=str(MAX[i] if j>0 else 1)
    for name,v,lo,hi,msg in report(a):
        if name=='Цветовой выбор':self.assertEqual(v,0)
        elif name!='Самооценка интеллекта':self.assertEqual(v,hi,name)
 def test_color_score(self):
    from itertools import permutations
    for raw in permutations('01234567'):
        order=''.join(raw)
        card=color_result(order)
        score=sum(abs(j-REFERENCE.index(c)) for j,c in enumerate(order))
        self.assertEqual(card['score'],score)
        self.assertEqual(score%2,0)
        lo,hi=BANDS[card['level']-1]
        self.assertTrue(lo<=score<=hi)
        if score==22:self.assertEqual((card['level'],card['span']),(5,'22–26'))
 def test_colors(self):
    from app import palette_order, palette_clicks
    from itertools import permutations
    for raw in permutations('01234567'):
        order=''.join(raw)
        self.assertEqual(palette_order(palette_clicks(order)),order)
    self.start()
    for rev,c in enumerate('0123456'):
        self.assertEqual(self.post('/save',color=c,rev=rev).status_code,302)
    from app import record
    with self.c.session_transaction() as sess:pid=sess['id']
    with app.app_context():
        self.assertEqual(json.loads(sql('SELECT answers FROM people WHERE id=?',pid).fetchone()[0])['q0_1'],'01234765')
    self.assertEqual(self.post('/save',color='7',rev=7).status_code,400)
    self.assertEqual(self.post('/save',action='undo',rev=7).status_code,302)
    self.assertIn('Из двух оставшихся',self.c.get('/study').text)
    with patch('app.live',True):
        self.assertNotIn('Отметить всё сразу',self.c.get('/study').text)
        self.assertEqual(self.post('/save',action='fill',rev=8).status_code,403)
    self.post('/delete',confirm='yes')
 def test_path(self):
    self.assertEqual(self.c.get('/export/raw').status_code,403)
    self.assertEqual(self.c.post('/start').status_code,403)
    self.assertIn('Анкета не создана',self.post('/start',age=17,course='М1',accept='1').text)
    random.seed(81)
    for z in range(10):
        code=self.start()
        rev=0
        for num,(i,js) in enumerate(PAGES):
            if z==0:
                page=self.c.get('/study').text
                self.assertNotIn('<h1>Раздел',page)
                self.assertNotIn('Кабинет исследователя',page)
                self.assertNotIn(f'<h1>{TITLES[i]}</h1>',page)
                if i==2:self.assertEqual(page.count('<textarea'),12)
            vals={}
            if i==0:
                for color in '0172564':
                    self.assertEqual(self.post('/save',color=color,rev=rev).status_code,302)
                    rev+=1
            else:
                vals={key(i,j):('ответ' if i==2 else str(random.randint(55 if i==7 else 1,MAX[i]))) for j in js}
            if num==1:
                self.assertEqual(self.post('/save',action='draft',rev=rev,**vals).status_code,200)
                self.assertEqual(self.post('/save',action='next',rev=rev,**vals).status_code,409)
                rev+=1
                self.c=app.test_client()
                self.c.get('/')
                self.post('/resume',code=code)
                self.assertIn('checked',self.c.get('/study').text)
            self.assertEqual(self.post('/save',action='next',rev=rev,**vals).status_code,302)
            rev+=1
        self.assertIn('Все разделы',self.c.get('/study').text)
        self.post('/save',rev=rev,action='finish')
        result=self.c.get('/study').text
        self.assertIn('Спасибо за участие',result)
        self.assertEqual(result.count('class=point>'),20)
        self.assertIn('Как связаны Ваши ответы',result)
    with patch.dict(os.environ,{'GIVEAWAY_URL':'https://example.org/channel'}):
        self.assertIn('href="https://example.org/channel"',self.c.get('/study').text)
        self.assertNotIn('href="https://example.org/channel"',self.c.get('/').text)
    self.assertTrue(self.c.get('/report.pdf').data.startswith(b'%PDF'))
    with patch('delivery.send') as send:
        for i in range(2):self.post('/email',agree='yes',email='test@example.org',repeat='test@example.org')
        send.assert_called_once()
    self.post('/lab',password='test')
    pid=re.search('/rate/([0-9a-f]+)',self.c.get('/lab').text)[1]
    self.assertEqual(self.c.get('/rate/'+pid).status_code,200)
    self.post('/rate/'+pid,tone0=-3,severity0=5)
    for path in ('/export/raw','/export/scores','/export/codes','/analysis'):self.assertEqual(self.c.get(path).status_code,200)
    self.post('/delete',confirm='yes')
    self.assertEqual(self.c.get('/study').status_code,302)
if __name__=='__main__':unittest.main()


