from browser import document as d, timer
rail=d['rail']
base=int(rail.attrs['data-base'])
total=int(rail.attrs['data-total'])
level=int(rail.attrs['data-start'])*5//total
messages=['','20% · Отличное начало!','40% · Здорово продвигаетесь!','60% · Больше половины позади!','80% · Осталось совсем немного!','100% · Вы справились! Спасибо!']
pending=[]
def show_next():
    notice=d['toast']
    if not pending:
        notice.class_name=''
        notice.text=''
        return
    notice.text=messages[pending[0]]
    notice.class_name='visible'
    def hide():
        notice.class_name=''
        pending.pop(0)
        if pending:timer.set_timeout(show_next,280)
    timer.set_timeout(hide,2600)
def update(event):
    global level
    amount=base+int(rail.attrs['data-current'])
    percent=amount*100//total
    d['ink'].style.height=str(100*amount/total)+'%'
    d['percent'].text=f'{percent}%'
    rail.attrs['aria-valuenow']=str(percent)
    milestone=amount*5//total
    for i,mark in enumerate(rail.select('i')):
        mark.class_name='reached' if i<milestone else ''
    if milestone>level:
        ready=not pending
        pending.extend(range(level+1,milestone+1))
        level=milestone
        if ready:show_next()
rail.bind('update',update)
