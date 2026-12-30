"""Library of Congress metadata, separate from local inventory and loans."""
import json
from pathlib import Path

root=Path(__file__).parent
records=json.loads((root/'catalog.json').read_text())
sources={x[0]:x for x in records}

def install(db):
    if db.execute('INSERT OR IGNORE INTO initialized VALUES(2)').rowcount:
        db.executemany('INSERT OR IGNORE INTO books VALUES(?,?,?,?,?,?,?)',
            [(isbn,title,author,publisher,year,topics[0],', '.join(topics))
             for isbn,title,author,publisher,year,topics,_,_,_ in records])

def details(book):
    row=sources.get(book['isbn'])
    if row:
        book.update(lccn=row[7],contents=row[6],year=row[4])
    return book
