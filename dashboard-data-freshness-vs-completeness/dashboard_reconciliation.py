import csv,sqlite3
from pathlib import Path
ROOT=Path(__file__).parent
DATA=[('complete','A',1,100,100),('complete','B',1,100,100),('missing','A',1,100,100),('missing','B',0,0,0),('empty','A',1,100,100),('empty','B',1,0,0),('late','A',1,100,100),('late','B',0,0,0),('duplicate','A',1,100,100),('duplicate','B',2,100,100),('mismatch','A',1,100,100),('mismatch','B',1,100,99)]
EXPECTED={'complete':(200,'ready',200),'missing':(100,'hold',None),'empty':(100,'ready',100),'late':(100,'hold',None),'duplicate':(200,'hold',None),'mismatch':(199,'hold',None)}

def run():
    with (ROOT/'delivery-sample.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.writer(f);writer.writerow(['scenario','unit','receipts','declared_rows','loaded_rows']);writer.writerows(DATA)
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE deliveries(scenario TEXT, unit TEXT, receipts INT, declared_rows INT, loaded_rows INT)')
        db.executemany('INSERT INTO deliveries VALUES (?,?,?,?,?)',DATA)
        rows=db.execute("""SELECT scenario, SUM(loaded_rows), CASE WHEN COUNT(DISTINCT unit)=2 AND SUM(CASE WHEN receipts=1 AND declared_rows=loaded_rows THEN 1 ELSE 0 END)=2 THEN 'ready' ELSE 'hold' END, CASE WHEN COUNT(DISTINCT unit)=2 AND SUM(CASE WHEN receipts=1 AND declared_rows=loaded_rows THEN 1 ELSE 0 END)=2 THEN SUM(loaded_rows) ELSE NULL END FROM deliveries GROUP BY scenario ORDER BY scenario""").fetchall()
        assert {name:(raw,status,total) for name,raw,status,total in rows}==EXPECTED
        return rows
if __name__=='__main__':
    for row in run():print(*row,sep=',')
