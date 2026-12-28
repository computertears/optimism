from methods import *
import numpy as np
import pandas as pd
from scipy.stats import pearsonr,spearmanr
from statsmodels.stats.multitest import multipletests
import statsmodels.api as sm
from itertools import combinations

def analyze(data,codes):
    df=pd.DataFrame([{r[0]:r[1] for r in report(a)} for a in data])
    tables=[]
    def add(title,d):
        tables.append((title,d.round(4).to_html(na_rep='—',border=0)))
    desc=df.describe().T.rename(columns=dict(count='N',mean='Среднее',std='Ст. отклонение'))
    for k in SCALES:
        x=np.array([items(a,k) for a in data])
        v=x.sum(1).var()
        if v>0:desc.loc[k,'α Кронбаха']=x.shape[1]/(x.shape[1]-1)*(1-x.var(0).sum()/v)
    add('Результаты и внутренняя согласованность',desc)
    pairs=[]
    for a,b in combinations(df,2):
        if min(df[a].nunique(),df[b].nunique())<2:continue
        for method,func in [('Пирсон',pearsonr),('Спирмен',spearmanr)]:
            coef,p=func(df[a],df[b])
            if np.isfinite(p):pairs.append([a,b,method,coef,p])
    if pairs:
        t=pd.DataFrame(pairs,columns=['Шкала A','Шкала Б','Метод','Коэффициент','p'])
        t['p (BH)']=multipletests(t.p,method='fdr_bh')[1]
        add('Корреляции · поправка Бенджамини — Хохберга',t.sort_values('p (BH)'))
    y=df['Диспозиционный оптимизм']
    x=sm.add_constant(df[['Эмоциональный интеллект как черта','Психологическое благополучие','Потребность в познании']],has_constant='add')
    if len(y)>len(x.columns)+1 and y.nunique()>1 and np.linalg.matrix_rank(x)==len(x.columns):
        m=sm.OLS(y,x).fit(cov_type='HC3')
        t=pd.DataFrame({'B':m.params,'SE HC3':m.bse,'p':m.pvalues,'Низ 95%':m.conf_int()[0],'Верх 95%':m.conf_int()[1]})
        for col in x.columns[1:]:
            t.loc[col,'VIF']=1/(1-sm.OLS(x[col],x.drop(columns=col)).fit().rsquared)
        add(f'Оптимизм · линейная регрессия, R² = {m.rsquared:.3f}, скорректированный R² = {m.rsquared_adj:.3f}',t)
    else:add('Регрессия · недостаточно независимых наблюдений или вариации',pd.DataFrame({'N':[len(y)]}))
    ratings={(pid,e):json.loads(d) for pid,e,d in codes}
    result=[]
    for first,second in combinations('ABC',2):
      for k,l in [('tone','Окраска'),('severity','Проблема'),('group','Группа мотивов')]:
        vals=[(v[k+str(j)],ratings[pid,second][k+str(j)]) for (pid,e),v in ratings.items() if e==first and (pid,second) in ratings for j in range(1,13) if v.get(k+str(j)) not in (None,'') and ratings[pid,second].get(k+str(j)) not in (None,'')]
        if vals:
            a,b=zip(*vals)
            metric=lambda i,j:float(i!=j) if k=='group' else (int(i)-int(j))**2
            from collections import Counter
            expected=sum(metric(i,j)*n*m for i,n in Counter(a).items() for j,m in Counter(b).items())/len(vals)**2
            result.append([first+' / '+second,l,len(vals),mean([i==j for i,j in vals]),1-mean([metric(i,j) for i,j in vals])/expected if expected else None])
    if result:add('Попарное согласие · взвешенная κ для баллов, обычная κ для групп',pd.DataFrame(result,columns=['Пара','Поле','Пар','Совпадение','κ']))
    return tables


def analyze_csv(source, destination):
    """Build a local aggregate report from the raw cabinet export."""
    import csv
    from html import escape
    data = []
    with open(source, encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream, delimiter=';')
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError('Нужен исходный CSV кабинета со всеми полями q1_1 … q8_18.')
        for line, row in enumerate(reader, 2):
            answers = {k: (row[k] or '').strip() for k in FIELDS}
            if not all(answers.values()):
                raise ValueError(f'В строке {line} есть пропуски.')
            data.append(answers)
    if len(data) < 3:
        raise ValueError('Для отчёта нужны хотя бы три завершённые анкеты.')
    tables = analyze(data, [])
    with open(destination, 'x', encoding='utf-8') as out:
        out.write('<!doctype html><html lang="ru"><meta charset="utf-8">'
                  '<title>Статистика исследования</title><style>'
                  'body{font:16px/1.5 system-ui;color:#183d39;margin:4%}'
                  'table{border-collapse:collapse}th,td{padding:6px 12px;border:1px solid #dce5df}'
                  'tr:nth-child(even){background:#f2f7f5}section{overflow:auto}</style>'
                  f'<h1>Статистика исследования</h1><p>Завершённых анкет — {len(data)}</p>')
        for title, table in tables:
            out.write(f'<h2>{escape(title)}</h2><section>{table}</section>')
        out.write('</html>')


if __name__ == '__main__':
    import argparse
    cli = argparse.ArgumentParser(description=analyze_csv.__doc__)
    cli.add_argument('source', help='responses.csv')
    cli.add_argument('destination', help='statistics.html')
    args = cli.parse_args()
    try:
        analyze_csv(args.source, args.destination)
    except (OSError, ValueError) as error:
        cli.error(str(error))
