"""Library of Congress metadata, separate from local inventory and loans."""
import json
from pathlib import Path

root=Path(__file__).parent
records=json.loads((root/'catalog.json').read_text(encoding='utf-8'))
sources={x[0]:x for x in records}

def install(db):
    if db.execute('INSERT INTO initialized VALUES(2) ON CONFLICT DO NOTHING').rowcount:
        db.executemany('INSERT INTO books VALUES(?,?,?,?,?,?,?) ON CONFLICT DO NOTHING',
            [(isbn,title,author,publisher,year,topics[0],', '.join(topics))
             for isbn,title,author,publisher,year,topics,_,_,_ in records])

def details(book):
    row=sources.get(book['isbn'])
    if row:
        book.update(lccn=row[7],contents=row[6],year=row[4])
    code=row[8] if row else ''
    categories={'QA':'Mathematics','TK':'Electrical engineering','TA':'Engineering',
                'TJ':'Mechanical engineering','TP':'Chemical engineering','TS':'Manufacturing',
                'HD':'Business & industry','HB':'Economics','HG':'Finance','HF':'Commerce'}
    if code.startswith('QA76') or book['isbn'] in {
            '9780262046305','9780262035613','9780132350884','9781491957660',
            '9780134610993','9780387310732','9780131103627'}:
        book['category']='Computer science'
    else:
        book['category']=categories.get(code[:2],'Technology' if code else book['subject'])
    return book
