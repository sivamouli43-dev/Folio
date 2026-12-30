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

import secrets
import click
from flask import session, g, render_template, redirect, abort
from werkzeug.security import generate_password_hash, check_password_hash

app.config.update(SECRET_KEY=secrets.token_hex(32), SESSION_COOKIE_SAMESITE='Lax',
                  SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_NAME='folio_session',
                  PERMANENT_SESSION_LIFETIME=28800)
with connect() as db:
    db.execute("""CREATE TABLE IF NOT EXISTS users(
        id TEXT PRIMARY KEY COLLATE NOCASE, name TEXT NOT NULL, department TEXT NOT NULL,
        role TEXT CHECK(role IN ('student','faculty','admin')), password_hash TEXT NOT NULL)""")

@app.cli.command('create-user')
@click.argument('role', type=click.Choice(['student','faculty','admin']))
@click.argument('uid')
@click.argument('name')
@click.argument('department')
@click.password_option()
def create_user(role,uid,name,department,password):
    if len(password)<10:
        raise click.ClickException('Use at least 10 characters.')
    with connect() as db:
        db.execute('INSERT INTO users VALUES(?,?,?,?,?)',
                   (uid,name,department,role,generate_password_hash(password)))

@app.before_request
def access():
    if request.endpoint=='static':
        return
    session.setdefault('csrf',secrets.token_urlsafe())
    if request.method=='POST' and request.form.get('csrf')!=session['csrf']:
        abort(400,'Session expired. Refresh the page and try again.')
    with connect() as db:
        g.user=db.execute('SELECT id,name,role,department FROM users WHERE id=?',
                          (session.get('uid'),)).fetchone()
    if request.endpoint not in ('home','register') and not g.user:
        if request.endpoint in ('books','match'):
            abort(401)
        return redirect('/')
    if request.endpoint=='match' and g.user['role']=='admin':
        abort(403)

@app.after_request
def private(response):
    if request.endpoint!='static':
        response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    return response

def sign_in(uid,role):
    session.clear()
    session.permanent=True
    session['uid']=uid
    return redirect('/'+role)

@app.route('/',methods=['GET','POST'])
def home():
    if g.user:
        return redirect('/'+g.user['role'])
    error=''
    if request.method=='POST':
        with connect() as db:
            u=db.execute('SELECT * FROM users WHERE id=? AND role=?',
                         (request.form['uid'].strip(),request.form['role'])).fetchone()
        if u and check_password_hash(u['password_hash'],request.form['password']):
            return sign_in(u['id'],u['role'])
        error='Check your role, college ID and password.'
    return render_template('auth.html',error=error)

@app.route('/register',methods=['GET','POST'])
def register():
    if g.user:
        return redirect('/')
    error=''
    if request.method=='POST':
        uid,name,dept=[request.form[k].strip() for k in ('uid','name','department')]
        password=request.form['password']
        if not re.fullmatch(r'[A-Za-z0-9._/-]{3,40}',uid):
            error='Use 3–40 letters, digits, dots, slashes, underscores or hyphens for your ID.'
        elif not (1<=len(name)<=70 and 1<=len(dept)<=80 and 10<=len(password)<=128):
            error='Enter your name, department and a password of 10–128 characters.'
        else:
            try:
                with connect() as db:
                    db.execute('INSERT INTO users VALUES(?,?,?,?,?)',
                               (uid,name,dept,'student',generate_password_hash(password)))
                return sign_in(uid,'student')
            except sqlite3.IntegrityError:
                error='That college ID is already registered.'
    return render_template('auth.html',register=True,error=error)

@app.post('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.get('/<role>')
def dashboard(role):
    if role!=g.user['role']:
        abort(403)
    members=[]
    if role=='admin':
        with connect() as db:
            members=db.execute('SELECT name,id,role,department FROM users ORDER BY rowid DESC').fetchall()
    return render_template('dashboard.html',user=dict(g.user),members=members)
