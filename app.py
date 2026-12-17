import os, sqlite3, secrets, hashlib, io, csv, re, time, hmac
from pathlib import Path
from datetime import datetime,timezone
from flask import Flask, request, session, redirect, abort, g, render_template, Response, flash, send_from_directory
from methods import *
from profile_text import chart,narrative,LEGEND,NOTE
import brython
from werkzeug.security import generate_password_hash, check_password_hash

env=os.environ
root=Path(__file__).parent
dburl=env.get('DATABASE_URL')
live=env.get('STUDY_MODE')=='live'
contact=env.get('CONTACT','')
policy=env.get('POLICY','')
secret=env.get('STUDY_SECRET')
admin=env.get('ADMIN_PASSWORD','')
local_hash=root/'instance'/'admin.hash'
def initialize_admin():
    if live or admin or local_hash.exists():return
    local_hash.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    password=secrets.token_urlsafe(18)
    with local_hash.open('x',encoding='ascii') as f:f.write(generate_password_hash(password))
    local_hash.chmod(0o600)
    print('Local admin /lab (save this password):',password,flush=True)

def local_login(password):
    if live or admin or not local_hash.is_file():return False
    return check_password_hash(local_hash.read_text('ascii').strip(),password)

if live and not (dburl and contact and policy and len(secret or '')>=40 and len(admin)>=16 and env.get('PROTOCOL_OK')=='yes'):
    raise RuntimeError('Проверьте параметры запуска в README')
app=Flask(__name__)
app.config.update(SECRET_KEY=secret or secrets.token_hex(32),SESSION_COOKIE_SECURE=live,SESSION_COOKIE_SAMESITE='Lax',MAX_CONTENT_LENGTH=240000)
dbfile=env.get('STUDY_DB',str(root/'demo.sqlite'))
def sql(q,*args):
    if 'db' not in g:
        if dburl:
            import psycopg
            g.db=psycopg.connect(dburl)
        else:
            g.db=sqlite3.connect(dbfile,timeout=10)
        g.db.autocommit=False if dburl else sqlite3.LEGACY_TRANSACTION_CONTROL
    return g.db.execute(q.replace('?','%s') if dburl else q,args)
@app.teardown_appcontext
def close(e):
    if 'db' in g:g.db.close()
with app.app_context():
    sql('CREATE TABLE IF NOT EXISTS people(id TEXT PRIMARY KEY, digest TEXT UNIQUE, profile TEXT, answers TEXT, page INTEGER, rev INTEGER, started TEXT, updated TEXT, finished TEXT)')
    sql('CREATE TABLE IF NOT EXISTS codes(id TEXT REFERENCES people(id) ON DELETE CASCADE, expert TEXT, data TEXT, PRIMARY KEY(id,expert))')
    sql('CREATE TABLE IF NOT EXISTS mail(id TEXT PRIMARY KEY REFERENCES people(id) ON DELETE CASCADE, address TEXT, state TEXT)')
    g.db.commit()
def now():return datetime.now(timezone.utc).isoformat(timespec='seconds')
def digest(s):return hashlib.sha256(s.strip().upper().replace('-','').replace(' ','').encode()).hexdigest()
@app.before_request
def guard():
    if request.endpoint in ('static','runtime'):return
    if request.method=='POST' and (not session.get('csrf') or request.form.get('csrf')!=session['csrf']):abort(403)
    session.setdefault('csrf',secrets.token_hex(20))
    if not dburl:sql('PRAGMA foreign_keys=ON')
@app.after_request
def headers(r):
    r.headers['X-Frame-Options']='DENY'
    r.headers['Referrer-Policy']='no-referrer'
    r.headers['X-Content-Type-Options']='nosniff'
    if request.endpoint not in ('runtime','static'):r.headers['Cache-Control']='no-store'
    return r
@app.get('/runtime/<name>')
def runtime(name):
    if name not in ['brython.js','brython_stdlib.js']:abort(404)
    return send_from_directory(Path(brython.__file__).parent/'data',name)
WORK=('Не работаю','Работаю по специальности','Работаю не по специальности','Работаю частично по специальности')
FAMILY=('В браке','В отношениях, без брака','Не в браке и не в отношениях')
GENDERS=('М','Ж')
PROFILE_KEYS=('age','course','gender','faculty','direction','work','family','children','child_count','consent')
def giveaway():
    from urllib.parse import urlsplit
    link=env.get('GIVEAWAY_URL','').strip()
    if not link:return ''
    url=urlsplit(link)
    if url.scheme!='https' or not url.hostname or url.username or any(c.isspace() for c in link):
        return ''
    return link

def testing_enabled():
    return not live and not dburl and env.get('TEST_FILL','1')=='1'

def view(mode,**kw):
    return render_template('main.html',mode=mode,test_fill=testing_enabled(),live=live,contact=contact,channel=giveaway(),policy=policy,work_options=WORK,family_options=FAMILY,genders=GENDERS,bank=BANK,fields=FIELDS,**kw)
def record():
    row=sql('SELECT id,answers,page,rev,finished FROM people WHERE id=?',session.get('id','')).fetchone()
    if not row:abort(403)
    return row[0],json.loads(row[1]),LEGACY[row[2]],*row[3:]

@app.get('/')
def home():return view('home')
@app.route('/start',methods=['GET','POST'])
def start():
    if request.method=='GET':return view('start')
    f=request.form
    if not (f.get('accept') and f.get('course') in ('Б4','С4','С5','С6','М1','М2') and 18<=f.get('age',0,type=int)<=110):
        return view('ineligible')
    direction=f.get('direction','').strip()
    count=f.get('child_count',type=int)
    if not (1<=len(direction)<=120 and f.get('work') in WORK and f.get('family') in FAMILY
            and f.get('gender') in GENDERS and count is not None and 0<=count<=99):
        flash('Проверьте направление, занятость, семейное положение и число детей. Если детей нет, укажите 0.')
        return view('start'),400
    code=secrets.token_hex(10).upper()
    pid=secrets.token_hex(12)
    info={k:f.get(k,'')[:35] for k in ('age','course','gender')}
    info.update(direction=direction,work=f['work'],family=f['family'],children='Да' if count else 'Нет',child_count=count,consent='v3')
    sql('INSERT INTO people VALUES(?,?,?,?,?,?,?,?,?)',pid,digest(code),json.dumps(info),'{}',0,0,now(),now(),None)
    g.db.commit()
    session['id']=pid
    return view('code',code='-'.join(code[i:i+4] for i in range(0,20,4)))
@app.post('/resume')
def resume():
    row=sql('SELECT id FROM people WHERE digest=?',digest(request.form.get('code',''))).fetchone()
    if not row:
        flash('Код не найден. Проверьте все пять групп символов.')
        return redirect('/')
    session['id']=row[0]
    _,a,n,_,done=record()
    if not done and 0<n<len(PAGES):
        missing=next((j for j in PAGES[n][1] if key(n,j) not in a),None)
        if missing:return redirect('/study#item-'+str(missing+1))
    return redirect('/study')
@app.post('/leave')
def leave():
    session.clear()
    return redirect('/')
@app.post('/delete')
def delete():
    pid,*_=record()
    if request.form.get('confirm')!='yes':abort(400)
    sql('DELETE FROM people WHERE id=?',pid)
    g.db.commit()
    session.clear()
    return view('deleted')
def palette_clicks(order):
    # Stored complete rankings run from most to least pleasant.
    return order[:5]+order[7]+order[6] if len(order)==8 else order[:7]

def palette_order(clicks):
    if len(clicks)<7:return clicks
    remaining=next(c for c in '01234567' if c not in clicks)
    return clicks[:5]+remaining+clicks[6]+clicks[5]

def color_tip(n):
    if n==7:return 'Готово! Оставшийся цвет занял своё место автоматически.'
    if n==5:return 'Осталось три цвета. Теперь выберите самый неприятный из них.'
    if n==6:return 'Из двух оставшихся цветов выберите самый неприятный. Последний цвет определится автоматически.'
    if n:return 'Выберите самый приятный цвет из оставшихся.'
    return 'Отключите ночной режим и цветовые фильтры. Выберите цвет, который сейчас кажется Вам самым приятным. Ориентируйтесь на сам цвет, без ассоциаций с одеждой или предметами.'

@app.get('/study')
def study():
    if not session.get('id'):
        flash('Для продолжения введите сохранённый код.')
        return redirect('/#resume')
    pid,a,n,rev,done=record()
    if done:
        rows=report(a)
        return view('report',color=color_result(a['q0_1']),groups=chart(rows),summary=narrative(rows),legend=LEGEND,note=NOTE,mail=sql('SELECT state FROM mail WHERE id=?',pid).fetchone(),smtp=bool(env.get('SMTP_HOST')))
    if n==len(PAGES):return view('finish',rev=rev)
    i,js=PAGES[n]
    clicks=palette_clicks(a.get('q0_1',''))
    other=sum(bool(a.get(field)) for field in FIELDS if field!='q0_1' and not field.startswith(f'q{i}_'))
    if i:other+=len(clicks)
    completed=len(clicks)+sum(bool(a.get(k)) for k in FIELDS if k!='q0_1')
    return view('study',other=other,total=len(FIELDS)+6,completed=completed,clicks=clicks,tip=color_tip(len(clicks)),i=i,n=n,rev=rev,guide=GUIDE[i],js=js,limit=MAX[i],colors=COLORS,order=a.get('q0_1',''),a=a,key=key,pct=round(100*len(a)/len(FIELDS)),uid=pid)
@app.post('/save')
def save():
    pid,a,n,rev,done=record()
    f=request.form
    act='pick' if 'color' in f else f.get('action','next')
    if done or rev!=f.get('rev',type=int):abort(409)
    if n==len(PAGES):
        if act not in ('back','finish'):abort(400)
        if act=='finish':
            if set(a)!=set(FIELDS):abort(400)
            done=now()
    else:
        i,js=PAGES[n]
        if act=='fill':
            if not testing_enabled() or i:abort(403)
        if i and act in ('pick','undo'):abort(400)
        if act not in ('back','pause','next','draft','pick','undo','fill'):abort(400)
        for j in js:
            k=key(i,j)
            v=f.get(k,'').strip()
            if i==0:
                v=a.get(k,'')
                clicks=palette_clicks(v)
                if act=='pick':
                    color=f['color']
                    if len(color)!=1 or color not in '01234567' or color in clicks or len(clicks)>=7:abort(400)
                    clicks+=color
                elif act=='undo':clicks=clicks[:-1]
                elif act=='fill':
                    clicks+=''.join(c for c in '01234567' if c not in clicks)[:7-len(clicks)]
                if act in ('pick','undo','fill'):v=palette_order(clicks)
            elif i==2:
                if len(v)>1200:abort(400)
            elif v and (not v.isdecimal() or len(v)>3 or not (55 if i==7 else 1)<=int(v)<=MAX[i]):abort(400)
            if v:a[k]=v
            else:a.pop(k,None)
            if act=='next' and (not v or (i==0 and len(v)!=8)):abort(400)
    n=max(0,n+int(act=='next')-int(act=='back'))
    if sql('UPDATE people SET answers=?,page=?,rev=rev+1,updated=?,finished=? WHERE id=? AND rev=?',json.dumps(a,ensure_ascii=False),PAGE_ID[n],now(),done,pid,rev).rowcount!=1:abort(409)
    g.db.commit()
    if act=='draft':return str(rev+1)
    if act in ('pick','undo','fill') and request.headers.get('X-Palette')=='1':
        return str(rev+1)+'|'+v+'|'+color_tip(len(clicks))
    if act=='pause':
        session.pop('id')
        flash('Ответы сохранены. Для продолжения введите личный код.')
        return redirect('/')
    return redirect('/study')
@app.errorhandler(409)
def conflict(e):return view('conflict'),409
@app.get('/report.pdf')
def pdf():
    from delivery import makepdf
    _,a,_,_,done=record()
    if not done:abort(403)
    return Response(makepdf(report(a),order=a['q0_1']),mimetype='application/pdf',headers={'Content-Disposition':'attachment; filename=report.pdf'})
@app.post('/email')
def email():
    from delivery import send
    pid,a,_,_,done=record()
    address=request.form.get('email','').strip()
    if not (done and env.get('SMTP_HOST') and request.form.get('agree') and re.fullmatch(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',address) and address==request.form.get('repeat')):abort(400)
    if not sql("INSERT INTO mail VALUES(?,?,'sending') ON CONFLICT(id) DO NOTHING",pid,address).rowcount:abort(409)
    g.db.commit()
    try:send(address,report(a),order=a['q0_1'])
    except Exception:
        sql('DELETE FROM mail WHERE id=?',pid)
        flash('Отправка не подтверждена. Скачайте отчёт здесь.')
    else:sql("UPDATE mail SET address='',state='sent' WHERE id=?",pid)
    g.db.commit()
    return redirect('/study')
@app.route('/lab',methods=['GET','POST'])
def lab():
    if request.method=='POST':
        pw=request.form.get('password','')
        role=next((k for k,v in [('admin',admin),('A',env.get('EXPERT_A')),('B',env.get('EXPERT_B'))] if v and hmac.compare_digest(v.encode(),pw.encode())),None)
        if not role and local_login(pw):role='admin'
        if role:
            session['role']=role
            return redirect('/lab')
        time.sleep(1)
        flash('Доступ закрыт. Проверьте пароль.')
    role=session.get('role')
    if not role:return view('login')
    rows=sql('SELECT id,page,started,updated,finished FROM people ORDER BY updated DESC').fetchall()
    rows=[(pid,LEGACY[n],st,up,end) for pid,n,st,up,end in rows]
    return view('lab',rows=[r for r in rows if r[4] or role=='admin'],count=sum(bool(r[4]) for r in rows),total=len(PAGES))
@app.route('/rate/<pid>',methods=['GET','POST'])
def rate(pid):
    role=session.get('role')
    if not role:abort(403)
    row=sql('SELECT answers FROM people WHERE id=? AND finished IS NOT NULL',pid).fetchone()
    if not row:abort(404)
    if request.method=='POST':
        data={}
        for j in range(12):
            for col in ('group','tone','severity','emotion','defense','conflict','note'):
                k=col+str(j)
                v=request.form.get(k,'').strip()[:800]
                if v and col in ('tone','severity') and v not in [str(x) for x in (range(-3,4) if col=='tone' else range(7))]:abort(400)
                data[k]=v
        sql('INSERT INTO codes VALUES(?,?,?) ON CONFLICT(id,expert) DO UPDATE SET data=excluded.data',pid,role,json.dumps(data))
        g.db.commit()
        flash('Оценки сохранены.')
        return redirect('/lab')
    prev=sql('SELECT data FROM codes WHERE id=? AND expert=?',pid,role).fetchone()
    return view('rate',a=json.loads(row[0]),d=json.loads(prev[0]) if prev else {})
def records():
    if session.get('role')!='admin':abort(403)
    return [(id,dict.fromkeys(PROFILE_KEYS,'') | json.loads(prof),json.loads(ans),st,end) for id,prof,ans,st,end in sql('SELECT id,profile,answers,started,finished FROM people WHERE finished IS NOT NULL')]
@app.get('/export/<kind>')
def export(kind):
    data=records()
    if kind=='codes':rows=[dict(id=i,expert=e,**json.loads(d)) for i,e,d in sql('SELECT * FROM codes')]
    elif kind=='raw':rows=[dict(id=i,started=s,finished=t,**pr,**{k:a[k] for k in FIELDS}) for i,pr,a,s,t in data]
    elif kind=='scores':rows=[dict(id=i,**pr,**{r[0]:r[1] for r in report(a)}) for i,pr,a,s,t in data]
    else:abort(404)
    if not rows:return 'Нет данных'
    out=io.StringIO()
    w=csv.writer(out,delimiter=';')
    columns=list(dict.fromkeys(k for row in rows for k in row))
    w.writerow(columns)
    for row in rows:w.writerow(["'"+str(v) if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) and not re.fullmatch('-[123]',v) else v for v in (row.get(k,'') for k in columns)])
    return Response('\ufeff'+out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':f'attachment; filename={kind}.csv'})
@app.get('/analysis')
def analysis():
    data=records()
    if len(data)<3:return 'Для расчёта нужны хотя бы три завершённые анкеты.'
    from analysis import analyze
    return view('analysis',tables=analyze([x[2] for x in data],list(sql('SELECT * FROM codes'))))
if __name__=='__main__':
    from waitress import serve
    initialize_admin()
    print('http://127.0.0.1:8138',flush=True)
    serve(app,host='127.0.0.1',port=8138)

