from browser import document as d, window as w, ajax, timer
form=d['quiz']
rev=d['rev']
status=d['status']
slot=form.attrs['data-slot']
buttons=d.select('button')
busy=False
dirty=False
conflict=False
controls=form.select('textarea, input:not([type=hidden])')
def values():
    return {el.name:el.value for el in controls if el.type!='radio' or el.checked}
def clear(*args):
    try:w.sessionStorage.removeItem(slot)
    except Exception:pass
def count():
    names=list(dict.fromkeys(el.name for el in controls))
    filled={k for k,v in values().items() if v.strip()}
    d['counter'].text=f'Ответов {len(filled)} из {len(names)}'
    d['rail'].attrs['data-current']=str(len(filled))
    d['rail'].dispatchEvent(w.Event.new('update'))
def change(*args):
    global dirty
    count()
    dirty=True
    status.text='Сохраняем…'
    try:w.sessionStorage.setItem(slot,w.JSON.stringify([rev.value,values()]))
    except Exception:pass
def complete(req):
    global busy,dirty,conflict
    busy=False
    if req.status==200 and req.text.strip().isdigit():
        rev.value=req.text.strip()
        if not dirty:
            clear()
            status.text='✓ Сохранено'
        else:change()
    elif req.status==409:
        conflict=True
        status.text='Другая вкладка изменила анкету. Скопируйте свои ответы и обновите страницу.'
    else:
        dirty=True
        status.text='Нет подтверждения. Не закрывайте вкладку. Повторяем…'
    for b in buttons:b.disabled=conflict
def sync():
    global dirty,busy
    if busy or not dirty or conflict:return
    if not w.navigator.onLine:
        status.text='Нет сети. Оставьте вкладку открытой.'
        return
    if any(not x.validity.valid and x.value and x.type=='number' for x in controls):return
    busy=True
    dirty=False
    for b in buttons:b.disabled=True
    req=ajax.ajax()
    req.bind('complete',complete)
    req.open('POST','/save',True)
    payload=w.FormData.new(form)
    payload.append('action','draft')
    req.send(payload)
def submit(ev):
    global dirty
    if busy or conflict or not w.navigator.onLine:
        ev.preventDefault()
        status.text='Дождитесь сохранения и подключения к сети.'
    else:
        dirty=False
        clear()
status.text='Автосохранение включено'
try:
    draft=w.sessionStorage.getItem(slot)
    if draft:
        version,data=w.JSON.parse(draft)
        if version==rev.value:
            for el in controls:
                v=getattr(data,el.name,None)
                if v is not None:
                    if el.type=='radio':el.checked=el.value==v
                    else:el.value=v
            change()
        else:clear()
except Exception:pass
def fill(ev):
    existing={k for k,v in values().items() if v.strip()}
    for el in controls:
        if el.name in existing:continue
        if el.type=='radio':
            if int(el.value)==(int(el.name.split('_')[1])%5)+1:el.checked=True
        elif el.type=='number':el.value='100'
        else:el.value='Тестовый ответ '+el.name.split('_')[1]
    change()
if 'fill' in d:d['fill'].bind('click',fill)
count()
form.bind('input',change)
form.bind('submit',submit)
timer.set_interval(sync,1000)
