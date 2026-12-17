"""Build the Pages files in a new directory. No credentials in this program."""
import argparse, html, re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
def build(origin, version, notice, output, local=False):
    if not (re.fullmatch(r'https://[a-zA-Z0-9.-]+',origin) or
            (local and origin=='http://127.0.0.1:8177')):
        raise ValueError('Укажите HTTPS-адрес без пути и завершающего слеша')
    if not re.fullmatch('[a-zA-Z0-9_-]{1,32}',version) or len(notice.strip())<40:
        raise ValueError('Проверьте версию и текст согласия')
    index=(ROOT/'index.html').read_text('utf8')
    index=index.replace('<footer style="text-align:center;padding:2rem"><a href="https://optimism-msu.duckdns.org/collect.php">Кабинет исследователя</a></footer>','')
    source=(ROOT/'survey.py').read_text('utf8')
    if 'optimism-static-v1' not in source:raise ValueError('Используйте исходную ознакомительную версию')
    index=index.replace("default-src 'self';",f"default-src 'self'; connect-src 'self' {origin};")
    index=index.replace('Пробное прохождение</small>','</small>')
    index=re.sub('<aside>Ознакомительная версия.*?</aside>','<aside>Черновик хранится в этом браузере. В конце Вы сможете отправить ответы исследователю.</aside>',index)
    index=index.replace('Попробовать →','Принять участие →').replace('</template>',f'<footer><a href="{origin}/collect.php">Кабинет исследователя</a></footer></template>',1)
    info=html.escape(notice).replace('\n','<br>')+'<br>Не указывайте имён или контактов в ответах. Черновик доступен в этом профиле браузера до удаления. Удаление локальной копии не отзывает отправленную анкету.'
    index=re.sub('<aside>Пробное прохождение.*?</aside>',lambda m:'<aside>'+info+'</aside>',index)
    index=index.replace('Я понимаю, что это пробное прохождение с локальным сохранением ответов.', 'Я учусь на экономическом факультете МГУ, ознакомился(-ась) с условиями и согласен(-на) на участие и обработку ответов.')
    index=index.replace('Удалить ответы','Удалить с устройства')
    source=source.replace("store_key='optimism-static-v1'",f"store_key='optimism-send-{version}-{urlsplit(origin).hostname}'")
    source=source.replace('        show(0)',"""        state['profile']={k:f.select_one('[name='+k+']:checked' if k in ('course','gender') else '[name='+k+']').value.strip() for k in ('age','course','gender','direction','family','work','child_count')}
        state['id']=str(w.crypto.randomUUID()).replace('-','')
        state['consent']=VERSION
        show(0)""")
    source=source.replace('Это ознакомительный отчёт. Результаты не являются диагнозом. Ответы не отправлены исследователю.', 'Результаты не являются диагнозом.</small><aside id="receipt" role="status"></aside><button id="submitData">Отправить ответы исследователю</button><small>')
    source=source.replace('Удалить ответы</button>', 'Удалить с устройства</button>')
    source=source.replace("    save(9)", """    save(9)
    submission()""")
    code=(ROOT/'submission.py').read_text('utf8')
    source=source.replace('level=(len(a)',f'VERSION={version!r}\nAPI={origin!r}\n'+code+'\nlevel=(len(a)')
    compile(source,'survey.py','exec')
    output.mkdir(parents=True,exist_ok=False)
    (output/'index.html').write_text(index,'utf8')
    (output/'survey.py').write_text(source,'utf8')

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    for arg in ('origin','version','notice','output'):cli.add_argument(arg)
    args=cli.parse_args()
    build(args.origin,args.version,Path(args.notice).read_text('utf8'),Path(args.output))
