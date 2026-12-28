"""Recalculate the 20 indicators locally from the external cabinet export."""
import csv
import sys
from methods import report, FIELDS

def calculate(source, destination):
    with open(source,encoding='utf-8-sig',newline='') as src, open(destination,'x',encoding='utf-8-sig',newline='') as dst:
        data=csv.DictReader(src,delimiter=';')
        writer=csv.writer(dst,delimiter=';')
        for index,row in enumerate(data):
            values=report({key:row[key] for key in FIELDS})
            if index==0:
                writer.writerow(['id']+[v[0] for v in values])
            identifier=row['id']
            if len(identifier)!=64 or any(c not in 'abcdef0123456789' for c in identifier):
                raise ValueError(f'Некорректный id в строке {index+2}')
            writer.writerow([identifier]+[v[1] for v in values])

if __name__=='__main__':
    calculate(*sys.argv[1:])
