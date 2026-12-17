import os, io, ssl, smtplib
from email.message import EmailMessage
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit

def makepdf(rows, sample=False, *, order):
    path=os.getenv('STUDY_FONT','C:/Windows/Fonts/arial.ttf' if os.name=='nt' else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
    pdfmetrics.registerFont(TTFont('Study',path))
    out=io.BytesIO()
    c=Canvas(out,pagesize=(595,842))
    c.setTitle('Эмоции и взгляд на жизнь · Ваши результаты')
    def line(x,y,s,size=10,color='#153f3d'):
        c.setFillColor(color)
        c.setFont('Study',size)
        c.drawString(x,y,s)
    from profile_text import chart,narrative,LEGEND,NOTE
    def para(text,y,size=11,step=17):
        for t in simpleSplit(text,'Study',size,505):
            line(44,y,t,size)
            y-=step
        return y
    def heading(title,page):
        line(44,794,('ПРИМЕР НА ВЫМЫШЛЕННЫХ ДАННЫХ' if sample else 'ФАКУЛЬТЕТ ПСИХОЛОГИИ МГУ'),9)
        line(518,794,f'{page} / 2',9)
        line(44,751,title,24)
    heading('Ваши результаты',1)
    y=para(LEGEND,720,10,14)-12
    for idx,(title,points) in enumerate(chart(rows)):
        ink='#165f56' if idx%2==0 else '#a6492e'
        line(44,y,title,13,ink)
        y-=21
        for name,value,lo,hi,x in points:
            size=min(10,10*244/pdfmetrics.stringWidth(name,'Study',10))
            line(44,y,name,size)
            line(292,y,str(lo),9)
            line(485,y,str(hi),9)
            line(526,y,value,10,ink)
            c.setStrokeColor('#dce5df')
            c.setLineWidth(3)
            c.line(320,y+3,473,y+3)
            c.setLineWidth(1)
            c.setStrokeColor('#91a9a0')
            c.line(396.5,y-2,396.5,y+8)
            c.setFillColor(ink)
            c.circle(320+1.53*x,y+3,4,fill=1,stroke=0)
            y-=16
        y-=11
    from methods import color_result
    result=color_result(order)
    line(44,y,'Ваш выбор цветов',14)
    line(460,y,str(result['score'])+' из 32',12)
    line(44,y-17,'Суммарное отклонение от аутогенной нормы',10)
    for i,label in enumerate(result['labels']):
        active=i+1==result['level']
        c.setFillColor('#16594f' if active else '#edf2ed')
        c.roundRect(44+i*73,y-46,68,21,5,fill=1,stroke=0)
        line(78+i*73-pdfmetrics.stringWidth(label,'Study',10)/2,y-39,label,10,'#ffffff' if active else '#153f3d')
    line(44,y-65,f"Ступень {result['level']} из 7. "+result['note'],9)
    for j,(label,swatches) in enumerate(result['rows']):
        line(44,y-86-18*j,label,10)
        for k,(color,_) in enumerate(swatches):
            c.setFillColor(color)
            c.roundRect(138+51*k,y-89-18*j,47,14,3,fill=1,stroke=0)
    para(result['explanation'],y-126,9,12)
    c.showPage()
    heading('Как связаны Ваши ответы',2)
    y=703
    for text in narrative(rows):
        y=para(text,y,12,19)-17
    c.setStrokeColor('#cddfd4')
    c.line(44,y,549,y)
    para(NOTE,y-28,10,15)
    c.save()

    return out.getvalue()

def send(addr,rows,*,order):
    e=os.environ
    m=EmailMessage()
    m['From']=e['SMTP_FROM']
    m['To']=addr
    m['Subject']='Эмоции и взгляд на жизнь · Ваш отчёт'
    m.set_content('Спасибо за участие в исследовании! Во вложении Ваш личный отчёт. Пожалуйста, не пересылайте его посторонним.')
    m.add_attachment(makepdf(rows,order=order),maintype='application',subtype='pdf',filename='report.pdf')
    with smtplib.SMTP_SSL(e['SMTP_HOST'],int(e.get('SMTP_PORT','465')),context=ssl.create_default_context(),timeout=20) as s:
        s.login(e['SMTP_USER'],e['SMTP_PASSWORD'])
        s.send_message(m)


