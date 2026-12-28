from browser import ajax

def submission():
    receipt=d['receipt']
    button=d['submitData']
    def confirmed():
        button.hidden=True
        receipt.text='Анкета получена исследователем. Спасибо!'
    if state.get('sent'):
        confirmed()
        return
    receipt.text='Ответы ещё не отправлены. Вы можете отправить анкету кнопкой ниже или просто прочитать отчёт.'
    def send():
        if button.disabled or state.get('sent'):return
        button.disabled=True
        receipt.text='Отправляем анкету…'
        def complete(req):
            try:
                accepted=req.status==200 and json.loads(req.text).get('saved') is True
            except Exception:
                accepted=False
            if accepted:
                state['sent']=True
                if read().get('id')==state['id']:save(9)
                confirmed()
            else:
                button.disabled=False
                receipt.text='Сервер не подтвердил получение. Проверьте соединение и повторите отправку.'
        def timeout():
            if not state.get('sent'):
                button.disabled=False
                receipt.text='Нет подтверждения от сервера. Повторите отправку.'
        body={k:state[k] for k in ('id','profile','answers','consent')}
        if state.get('tracking'):body['times']=[int(x/1000) for x in state['times']]
        ajax.post(API+'/collect.php?action=submit',data=json.dumps(body,ensure_ascii=False),
                  headers={'Content-Type':'application/json'},timeout=20,ontimeout=timeout,oncomplete=complete)
    bind('submitData',send)
