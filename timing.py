# Only participants who opt in send events. Never include a field value.
section=0
last=0
interacted=0
item=0
def now():
    return int(w.performance.now())
def tick():
    global last
    t=now()
    if section:
        elapsed=max(0,min(interacted+90000,t)-last)
        state['times'][section-1]+=elapsed
    last=t
def enter(i):
    global section,last,item,interacted
    if not state.get('tracking'):return
    if section:track('leave')
    section=i
    item=next((k+1 for k in range(len(BANK[i])) if not a.get(key(i,k))),len(BANK[i]))
    state.setdefault('times',[0]*8)
    last=interacted=now()
def activity(name):
    global item,interacted
    if not section:return
    tick()
    interacted=now()
    item=int(name.split('_')[1])
def track(kind):
    global section
    if not section or state.get('sent'):return
    tick()
    state['seq']=state.get('seq',0)+1
    data=dict(id=state['id'],consent=VERSION,step=section,item=item,kind=kind,
              seq=state['seq'],times=[int(x/1000) for x in state['times']])
    save(section)
    if kind in ('pause','finish','leave'):section=0
    try:
        w.fetch(API+'/collect.php?action=event',w.JSON.parse(json.dumps(dict(
            method='POST',body=json.dumps(data),keepalive=True,credentials='omit'))))
    except Exception:pass
def visibility(ev):
    global last
    if d.hidden:
        track('hidden')
    else:
        last=now()
        track('resume')
d.bind('visibilitychange',visibility)
w.bind('pagehide',lambda e:track('hidden') if not d.hidden else None)
timer.set_interval(lambda:track('active') if section and not d.hidden and now()-interacted<90000 else None,30000)
