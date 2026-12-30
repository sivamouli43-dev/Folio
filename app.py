import io, re, sqlite3
from pathlib import Path
import pymupdf
from docx import Document
from flask import Flask, request

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 6 * 1024**2
seed = [
('9780262046305','Introduction to Algorithms','Thomas H. Cormen et al.','MIT Press','4th','Algorithms','Sorting, Graph Algorithms, Dynamic Programming, Data Structures',5,3),
('9780262035613','Deep Learning','Ian Goodfellow et al.','MIT Press','1st','Machine Learning','Deep Learning, Neural Networks, Convolutional Networks, Computer Vision, Machine Learning',4,2),
('9780132350884','Clean Code','Robert C. Martin','Prentice Hall','1st','Software Engineering','Java, Software Engineering, Refactoring, Testing, Programming',3,1),
('9781491957660','Python for Data Analysis','Wes McKinney','O’Reilly','2nd','Data Science','Python, Pandas, NumPy, Data Analysis, Data Science',6,4),
('9780134610993','Artificial Intelligence: A Modern Approach','Stuart Russell & Peter Norvig','Pearson','4th','Artificial Intelligence','Artificial Intelligence, Search, Machine Learning, Robotics, Neural Networks',3,0),
('9780387310732','Pattern Recognition and Machine Learning','Christopher Bishop','Springer','1st','Machine Learning','Machine Learning, Classification, Regression, Neural Networks, Probability',4,1),
('9780131103627','The C Programming Language','Brian Kernighan & Dennis Ritchie','Prentice Hall','2nd','Programming','C Programming, Pointers, Arrays, Data Structures',3,2)]
db_path=Path(__file__).with_name('catalog.sqlite')
def connect():
    db=sqlite3.connect(db_path)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db

with connect() as db:
    db.executescript("""
    CREATE TABLE IF NOT EXISTS books(isbn TEXT PRIMARY KEY,title TEXT,author TEXT,publisher TEXT,edition TEXT,subject TEXT,topics TEXT);
    CREATE TABLE IF NOT EXISTS copies(isbn TEXT REFERENCES books,number INTEGER,available INTEGER CHECK(available IN (0,1)),PRIMARY KEY(isbn,number));
    """)
    for *book,total,free in seed:
        if db.execute('INSERT OR IGNORE INTO books VALUES(?,?,?,?,?,?,?)',book).rowcount:
            db.executemany('INSERT INTO copies VALUES(?,?,?)',[(book[0],i+1,int(i<free)) for i in range(total)])

@app.get('/')
def home():
    return app.send_static_file('index.html')

@app.get('/books')
def books():
    with connect() as db:
        return [dict(b) for b in db.execute('SELECT b.*, count(*) total,sum(available) free FROM books b JOIN copies USING(isbn) GROUP BY b.rowid ORDER BY b.rowid')]

@app.post('/match')
def match():
    data=request.form.get('text','')
    file=request.files.get('file')
    if file:
        try:
            ext=Path(file.filename).suffix.lower()
            if ext=='.pdf':
                with pymupdf.open(stream=file.read(),filetype='pdf') as pdf:
                    data='\n'.join(p.get_text() for p in pdf)
            elif ext=='.docx':
                import zipfile
                with zipfile.ZipFile(file) as z:
                    if sum(i.file_size for i in z.infolist())>25000000: raise ValueError
                file.seek(0)
                data='\n'.join(p.text for p in Document(file).paragraphs)
            elif ext=='.txt': data=file.read().decode()
            else: raise ValueError
        except Exception: return 'Cannot read file',400
    if not data.strip() or len(data)>100000:return 'Invalid text',400
    units=re.split(r'(?im)^\s*(?:unit|module)\s+([ivx]+|\d+)\b',data)
    pairs=zip(units[1::2],units[2::2]) if len(units)>1 else [('',data)]
    result=[]
    catalogue=books()
    for number,body in pairs:
        words=set(re.findall('[a-z0-9]+',body.lower()))
        for alias,terms in {'ml':'machine learning','ai':'artificial intelligence','cnn':'convolutional networks','ann':'neural networks','dsa':'data structures algorithms','rnn':'neural networks'}.items():
            if alias in words: words.update(terms.split())
        matches=[]
        for b in catalogue:
            hits=[t for t in b['topics'].split(', ') if set(t.lower().split())<=words]
            if hits: matches.append(dict(**b,hits=hits))
        result.append(dict(unit='Unit '+number if number else 'All topics',books=sorted(matches,key=lambda b:-len(b['hits']))))
    return result
