from browser import document as d,window as w, timer
import json
target=d['screen']
store_key='optimism-send-study2-optimism-msu.duckdns.org'
def read():
    try:return json.loads(w.localStorage.getItem(store_key) or '{}')
    except Exception:return {}
state=read()
a=state.get('answers',{})
level=0
def progress():
    global level
    amount=len(a)
    pct=100*amount//195
    d['ink'].style.height=str(100*amount/195)+'%'
    d['percent'].text=f'{pct}%'
    d['rail'].attrs['aria-valuenow']=str(pct)
    for i,mark in enumerate(d['rail'].select('i')):
        mark.class_name='reached' if pct>=(i+1)*20 else ''
    if pct//20>level:
        level=pct//20
        notice=d['toast']
        notice.text=['','20% · Отличное начало!','40% · Здорово продвигаетесь!','60% · Больше половины позади!','80% · Осталось совсем немного!','100% · Вы справились! Спасибо!'][level]
        notice.class_name='visible'
        timer.set_timeout(lambda:setattr(notice,'class_name',''),2600)

def save(page):
    state.update(page=page,answers=a)
    try:
        w.localStorage.setItem(store_key,json.dumps(state,ensure_ascii=False))
        return True
    except Exception:return False

def bind(k,fn):
    d[k].bind('click',lambda ev:fn())
def go_top():
    w.scrollTo(0,0)
def remove():
    global section
    if not w.confirm('Удалить черновик с этого устройства? Уже отправленные данные сохранятся у исследователя.'):return
    section=0
    try:w.localStorage.removeItem(store_key)
    except Exception:pass
    w.location.reload()
def mount(name,content):
    target.class_name=name
    target.html=content
    go_top()
def home():
    mount('home',d['intro'].innerHTML)
    if state:
        d['new'].text='Продолжить' if state.get('page',0)<9 else 'Открыть результаты'
        bind('new',lambda:show(state['page']))
        d['erase'].hidden=False
        bind('erase',remove)
    else:bind('new',start)

def start():
    mount('start',d['about'].innerHTML)
    def accept(ev):
        ev.preventDefault()
        f=ev.currentTarget
        age=int(f.select_one('[name=age]').value)
        if age<18:
            w.alert('Исследование рассчитано на участников от 18 лет.')
            return
        state['profile']={k:f.select_one('[name='+k+']:checked' if k in ('course','gender') else '[name='+k+']').value.strip() for k in ('age','course','gender','direction','family','work','child_count')}
        state['id']=str(w.crypto.randomUUID()).replace('-','')
        state['consent']=VERSION
        state['tracking']=f.select_one('[name=tracking]').checked
        show(1)
    target.select_one('form').bind('submit',accept)
    bind('exit',home)

def show(i):
    if i==9:
        return results()
    mount('study',d['section'+str(i)].innerHTML)
    enter(i)
    form=d['quiz']
    controls=form.select('textarea, input:not([type=hidden])')
    def refresh():
        ok=save(i)
        d['status'].text='✓ На устройстве' if ok else 'Сохранение недоступно. Не закрывайте страницу.'
        if i:
            n=sum(bool(a.get(key(i,j))) for j in range(len(BANK[i])))
            d['counter'].text=f'{i}/8 · Ответов {n} из {len(BANK[i])}'
        progress()
    for el in controls:
        if el.type=='radio':el.checked=a.get(el.name)==el.value
        else:el.value=a.get(el.name,'')
    def change(ev):
        el=ev.target
        activity(el.name)
        val=el.value.strip()
        if val and el.validity.valid:a[el.name]=val
        else:a.pop(el.name,None)
        refresh()
    def click(ev):
        ev.preventDefault()
        b=ev.currentTarget
        if b.value=='pause':
            track('pause')
            if save(i):home()
            else:w.alert('Включите локальное хранилище, чтобы сохранить ответы.')
        elif b.value=='back':show(i-1)
        elif b.value=='next' and form.reportValidity():
            if any(not a.get(key(i,j)) for j in range(len(BANK[i]))):
                w.alert('Заполните все поля, включая пропущенные фразы.')
                return
            if i==8 and not w.confirm('Завершить прохождение и открыть отчёт?'):return
            show(i+1)
    form.bind('input',change)
    form.bind('submit',lambda ev:ev.preventDefault())
    for b in target.select('button'):
        if b.id!='erase':b.bind('click',click)
    bind('erase',remove)
    refresh()
    track("enter")
    answered=[j for j in range(len(BANK[i])) if a.get(key(i,j))]
    missing=[j for j in range(len(BANK[i])) if not a.get(key(i,j))]
    if i and answered and missing:d['item-'+str(missing[0]+1)].scrollIntoView()

def results():
    for i in range(1,9):
        if any(not a.get(key(i,j)) for j in range(len(BANK[i]))):return show(i)
    track('finish')
    rows=report(a)
    out='''<div class="spread"><button id="print">Печать / PDF</button><button class="light" id="exit">На главную</button></div>
    <h1>Что Вы рассказали о себе</h1>
    <p>Спасибо за время, которое Вы уделили исследованию. Прочитайте эти наблюдения и отметьте, с чем хочется поспорить. Ваш собственный пример может сказать о Вас больше, чем общая формулировка.</p>
    <aside id="receipt" role="status"></aside><button id="submitData">Отправить ответы исследователю</button>
    <section class="story">'''
    for title,body,question in narrative(rows,a):
        out+=f'<article><h2>{title}</h2><p>{body}</p><em>{question}</em></article>'
    out+='''</section><h2>Как читать этот текст</h2><p>Это небольшой набор заданий, почти все они основаны на самоотчёте. На ответы могли повлиять настроение и то, какие ситуации вспомнились сегодня. Текст подготовлен с помощью ИИ и подобран по правилам в браузере. ИИ может ошибаться. Здесь нет диагноза, прогноза или сравнения с другими студентами. Свободные ответы автоматически не интерпретируются.</p>'''
    mount('report',out+'<p><button id="erase" class="light">Удалить с устройства</button></p>')
    save(9)
    submission()
    bind('erase',remove)
    bind('exit',home)
    bind('print',lambda:w.print())

VERSION='study2'
API='https://optimism-msu.duckdns.org'

# SUBMISSION

level=len(a)*5//195
home()
