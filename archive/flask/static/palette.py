from browser import document as d, window as w, ajax
form=d['quiz']
buttons=form.select('button')
cards=form.select('.palette button')
def complete(req):
    if req.status!=200 or '|' not in req.text:
        d['status'].text='Проверьте соединение и обновите страницу.'
        return
    revision,order,tip=req.text.split('|')
    d['rev'].value=revision
    for b in buttons:b.disabled=False
    for card in cards:
        card.disabled=card.value in order
        card.hidden=card.disabled
    d['next'].disabled=len(order)!=8
    d['undo'].disabled=not order
    n=min(len(order),7)
    d['tip'].text=tip
    d['counter'].text=f'Выбрано {n} из 7'
    d['status'].text='✓ Сохранено'
    d['rail'].attrs['data-current']=str(n)
    d['rail'].dispatchEvent(w.Event.new('update'))
def choose(ev):
    ev.preventDefault()
    target=ev.currentTarget
    payload=w.FormData.new(form)
    payload.append(target.name,target.value)
    for b in buttons:b.disabled=True
    d['status'].text='Сохраняем…'
    req=ajax.ajax()
    req.bind('complete',complete)
    req.open('POST','/save',True)
    req.set_header('X-Palette','1')
    req.send(payload)
for b in cards+[d['undo']]:b.bind('click',choose)

if 'fill' in d:d['fill'].bind('click',choose)
