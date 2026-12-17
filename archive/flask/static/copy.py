from browser import document as d, window as w
field=d['personal']
msg=d['copymsg']
def success(*args):
    msg.text='✓ Код скопирован в буфер обмена. Сохраните его в надёжном месте.'
def failed(*args):
    field.select()
    msg.text='Автокопирование недоступно. Нажмите на код или скопируйте выделенный текст вручную.'
def copy(*args):
    try:
        w.navigator.clipboard.writeText(field.value).then(success,failed)
    except Exception:failed()
field.bind('click',copy)
copy()
