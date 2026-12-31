from collection_data import install,details
from datetime import date, timedelta
import io, os, re, sqlite3, secrets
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
space = os.getenv("FOLIO_NEON") == "1"
database_url = os.getenv("DATABASE_URL") if space else None
if space and not database_url:
    raise RuntimeError("Add DATABASE_URL as a Space secret.")
production = space or os.getenv("FOLIO_PRODUCTION") == "1" or os.getenv("RENDER") == "true"
secret = os.getenv("SECRET_KEY")
admin_password = os.getenv("FOLIO_ADMIN_PASSWORD")
data_dir = os.getenv("FOLIO_DATA_DIR")
if production:
    if not secret or len(secret) < 32:
        raise RuntimeError("Set SECRET_KEY to at least 32 random characters.")
    if not admin_password or len(admin_password.strip()) < 12:
        raise RuntimeError("Set FOLIO_ADMIN_PASSWORD to a strong password of at least 12 characters.")
    if not database_url and (not data_dir or not Path(data_dir).is_absolute() or not Path(data_dir).is_dir()):
        raise RuntimeError("Set FOLIO_DATA_DIR to the mounted persistent disk directory.")
db_path = (Path(data_dir) if data_dir else Path(__file__).parent) / "catalog.sqlite"
def connect():
    if database_url:
        from postgres import connection
        return connection(database_url, space)
    db=sqlite3.connect(db_path)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db

def sqlite_schema(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS books(isbn TEXT PRIMARY KEY,title TEXT,author TEXT,publisher TEXT,edition TEXT,subject TEXT,topics TEXT);
    CREATE TABLE IF NOT EXISTS copies(isbn TEXT REFERENCES books,number INTEGER,available INTEGER CHECK(available IN (0,1)),PRIMARY KEY(isbn,number));
    """)
    db.execute("CREATE TABLE IF NOT EXISTS initialized (id INTEGER PRIMARY KEY)")
    db.execute("""CREATE TABLE IF NOT EXISTS faculty_requests(
        request_id INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT UNIQUE COLLATE NOCASE NOT NULL,name TEXT NOT NULL,department TEXT NOT NULL,
        password_hash TEXT NOT NULL, submitted TEXT DEFAULT CURRENT_TIMESTAMP)""")

    db.execute("""CREATE TABLE IF NOT EXISTS users(
        id TEXT PRIMARY KEY COLLATE NOCASE, name TEXT NOT NULL, department TEXT NOT NULL,
        role TEXT CHECK(role IN ('student','faculty','admin')), password_hash TEXT NOT NULL)""")

    db.executescript("""
    CREATE TABLE IF NOT EXISTS loans(
        id INTEGER PRIMARY KEY, isbn TEXT NOT NULL, number INTEGER NOT NULL,
        title TEXT NOT NULL, borrower TEXT NOT NULL REFERENCES users(id),
        issued TEXT NOT NULL, due TEXT NOT NULL, returned TEXT,
        issued_by TEXT NOT NULL REFERENCES users(id), returned_by TEXT REFERENCES users(id));
    CREATE UNIQUE INDEX IF NOT EXISTS one_open_loan ON loans(isbn,number) WHERE returned IS NULL;
    CREATE INDEX IF NOT EXISTS by_member ON loans(borrower,returned);
    """)

    db.execute('''CREATE TABLE IF NOT EXISTS access_state(
        id TEXT PRIMARY KEY COLLATE NOCASE, blocked INTEGER DEFAULT 0, version INTEGER DEFAULT 0)''')
    db.execute('''CREATE VIEW IF NOT EXISTS enabled_users AS
        SELECT u.*,coalesce(s.version,0) version FROM users u LEFT JOIN access_state s ON s.id=u.id
        WHERE coalesce(s.blocked,0)=0 ''')

    db.execute('''CREATE TABLE IF NOT EXISTS storage_keys(
        id TEXT PRIMARY KEY COLLATE NOCASE, generation TEXT NOT NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS past_loans(
        isbn TEXT, title TEXT,number INTEGER, issued TEXT,due TEXT,returned TEXT,role TEXT)''')


def initialize():
    with connect() as db:
        if database_url:
            db.executescript(Path(__file__).with_name("postgres.sql").read_text(encoding="utf-8"))
        else:
            sqlite_schema(db)
        first=db.execute("INSERT INTO initialized VALUES(1) ON CONFLICT DO NOTHING").rowcount
        for *book,total,free in (seed if first else []):
            if db.execute('INSERT INTO books VALUES(?,?,?,?,?,?,?) ON CONFLICT DO NOTHING',book).rowcount:
                db.executemany('INSERT INTO copies VALUES(?,?,?)',[(book[0],i+1,int(i<free)) for i in range(total)])

        install(db)
        if db.execute("INSERT INTO initialized VALUES(3) ON CONFLICT DO NOTHING").rowcount:
            db.execute("""INSERT INTO copies(isbn,number,available)
                          SELECT b.isbn,n.number,1 FROM books b
                          CROSS JOIN (SELECT 1 number UNION ALL SELECT 2 UNION ALL SELECT 3) n
                          WHERE NOT EXISTS(SELECT 1 FROM copies c WHERE c.isbn=b.isbn)""")


initialize()

@app.get('/books')
def books():
    with connect() as db:
        return [details(dict(b)) for b in db.execute('SELECT b.*, count(number) total,coalesce(sum(available),0) free FROM books b LEFT JOIN copies USING(isbn) GROUP BY b.isbn ORDER BY b.rowid')]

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
                doc=Document(file)
                data='\n'.join(block.text if hasattr(block,'text') else '\n'.join(' '.join(c.text for c in row.cells) for row in block.rows) for block in doc.iter_inner_content())
            elif ext=='.txt': data=file.read().decode()
            else: raise ValueError
        except Exception: return 'Cannot read file',400
    if not data.strip() or len(data)>100000:return 'Invalid text',400
    try:
        return recommend(data,books())
    except ValueError as exc:
        return str(exc),400

from semantic import recommend
import click
from flask import flash, session, g, render_template, redirect, abort
from werkzeug.security import generate_password_hash, check_password_hash

app.config.update(SECRET_KEY=secret or secrets.token_hex(32), SESSION_COOKIE_SECURE=production, SESSION_COOKIE_SAMESITE='Lax',
                  SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_NAME='folio_session',
                  PERMANENT_SESSION_LIFETIME=28800)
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


if admin_password:
    with connect() as db:
        admin=db.execute("SELECT role,password_hash FROM users WHERE id='mprasad'").fetchone()
        if not admin:
            db.execute("INSERT INTO users VALUES(?,?,?,?,?)",
                       ("mprasad","M Prasad","CSE","admin",generate_password_hash(admin_password)))
        elif admin["role"] != "admin":
            raise RuntimeError("The administrator ID is already assigned to a non-admin account.")
        elif not check_password_hash(admin["password_hash"],admin_password):
            db.execute("UPDATE users SET password_hash=? WHERE id='mprasad'",
                       (generate_password_hash(admin_password),))
            db.execute("""INSERT INTO access_state(id,version) VALUES('mprasad',1)
                          ON CONFLICT(id) DO UPDATE SET version=access_state.version+1""")


@app.get('/healthz')
def health():
    try:
        with connect() as db:
            db.execute("SELECT 1 FROM books LIMIT 1").fetchone()
    except sqlite3.Error:
        return {"status":"unavailable"},503
    return {"status":"ok"}


@app.before_request
def access():
    if request.endpoint in ('static','health'):
        return
    session.setdefault('csrf',secrets.token_urlsafe())
    if request.method=='POST' and request.form.get('csrf')!=session['csrf']:
        abort(400,'Session expired. Refresh the page and try again.')
    g.user=None
    if session.get('uid'):
        with connect() as db:
            g.user=db.execute('SELECT id,name,role,department,(SELECT generation FROM storage_keys WHERE id=enabled_users.id) generation FROM enabled_users WHERE id=? AND version=?',
                          (session.get('uid'),session.get('version',0))).fetchone()
    if request.path.startswith('/admin/') and (not g.user or g.user['role']!='admin'):
        abort(403)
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
    if production:
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='same-origin'
    return response

def sign_in(uid,role,version=None):
    if version is None:
        with connect() as db:
            version=db.execute('SELECT version FROM enabled_users WHERE id=?',(uid,)).fetchone()[0]
    session.clear()
    session.permanent=True
    session['uid']=uid
    session['version']=version
    return redirect('/'+role)

@app.route('/',methods=['GET','POST'])
def home():
    if g.user:
        return redirect('/'+g.user['role'])
    error=''
    if request.method=='POST':
        with connect() as db:
            u=db.execute('SELECT * FROM enabled_users WHERE id=? AND role=?',
                         (request.form['uid'].strip(),request.form['role'])).fetchone()
        if u and check_password_hash(u['password_hash'],request.form['password']):
            return sign_in(u['id'],u['role'],u['version'])
        if request.form['role']=='faculty':
            with connect() as db:
                pending=db.execute('SELECT password_hash FROM faculty_requests WHERE id=?',
                                   (request.form['uid'].strip(),)).fetchone()
            if pending and check_password_hash(pending[0],request.form['password']):
                return render_template('auth.html',pending=True)
        error='Check your role, college ID and password.'
    return render_template('auth.html',error=error)

@app.route('/register',methods=['GET','POST'])
def register():
    if g.user:
        return redirect('/')
    error=''
    if request.method=='POST':
        role='faculty' if request.form.get('role')=='faculty' else 'student'
        uid,name,dept=[request.form[k].strip() for k in ('uid','name','department')]
        password=request.form['password']
        if not re.fullmatch(r'[A-Za-z0-9._/-]{3,40}',uid):
            error='Use 3–40 letters, digits, dots, slashes, underscores or hyphens for your ID.'
        elif not (1<=len(name)<=70 and 1<=len(dept)<=80 and 10<=len(password)<=128):
            error='Enter your name, department and a password of 10–128 characters.'
        else:
            try:
                verifier=generate_password_hash(password)
                with connect() as db:
                    db.execute('BEGIN IMMEDIATE')
                    if db.execute('SELECT 1 FROM faculty_requests WHERE id=?',(uid,)).fetchone():
                        raise sqlite3.IntegrityError
                    if role=='faculty':
                        if db.execute('SELECT 1 FROM users WHERE id=?',(uid,)).fetchone():
                            raise sqlite3.IntegrityError
                        db.execute('INSERT INTO faculty_requests(id,name,department,password_hash) VALUES(?,?,?,?)',
                                   (uid,name,dept,verifier))
                        flash('Faculty request sent. You can sign in once an administrator approves it.')
                        return redirect('/')
                    db.execute('INSERT INTO users VALUES(?,?,?,?,?)',(uid,name,dept,role,verifier))
                return sign_in(uid,role)
            except sqlite3.IntegrityError:
                error='That college ID is already registered or pending approval.'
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
            members=db.execute("SELECT name,id,role,department FROM users WHERE role IN ('student','faculty') ORDER BY rowid DESC").fetchall()
    return render_template('dashboard.html',user=dict(g.user),members=members)

import csv
import zipfile
from openpyxl import load_workbook

fields = ('isbn','title','author','publisher','edition','subject','topics')
headers = (*fields,'copies','available')

def read_import(file):
    ext=Path(file.filename).suffix.lower()
    if ext not in ('.xlsx','.csv'):
        raise ValueError('Choose a CSV or Excel .xlsx file.')
    try:
        if ext=='.csv':
            rows=csv.reader(io.StringIO(file.read().decode('utf-8-sig')), strict=True)
        else:
            with zipfile.ZipFile(file) as z:
                if sum(i.file_size for i in z.infolist())>32_000_000:
                    raise RuntimeError
            file.seek(0)
            sheet=load_workbook(file,read_only=True).worksheets[0]
            if (sheet.max_column or 0)>32 or (sheet.max_row or 0)>10001:
                raise RuntimeError
            rows=sheet.iter_rows(values_only=True,max_col=32)
        names=[str(x or '').lower().strip() for x in next(rows)]
        if not set(headers)<=set(names) or any(names.count(k)!=1 for k in headers):
            raise KeyError
        for n,row in enumerate(rows,2):
            if n>10001:
                raise RuntimeError
            if any(v is not None and str(v).strip() for v in row):
                yield n,dict(zip(names,row))
    except KeyError:
        raise ValueError('Use the column names in the template.')
    except Exception:
        raise ValueError('Unreadable file or import exceeds 10,000 rows or 32 MB expanded.')

def metadata(data):
    values=[str(data.get(k) or '').strip() for k in fields]
    isbn=re.sub(r'[- ]','',values[0].upper())
    if not re.fullmatch(r'[0-9]{9}[0-9X]|97[89][0-9]{10}',isbn):
        raise ValueError('Enter an ISBN-10 or ISBN-13.')
    weights=range(10,0,-1) if len(isbn)==10 else [1,3]*7
    if sum(w*int(x,11) if x!='X' else w*10 for w,x in zip(weights,isbn))%(11 if len(isbn)==10 else 10):
        raise ValueError('Invalid ISBN checksum.')
    values[0]=isbn
    for k,v in zip(fields,values):
        if not v or len(v)>500 or v.startswith('='):
            raise ValueError(f'Check {k}. Use 1–500 characters without formulas.')
    return values

def add_title(db,data):
    values=metadata(data)
    try:
        count=int(str(data['copies']))
        free=int(str(data['available']))
        if not 0<=free<=count or not 1<=count<=500:
            raise ValueError
    except (KeyError,ValueError):
        raise ValueError('Use 1–500 copies and an available count between zero and the total.')
    if not db.execute('INSERT INTO books VALUES(?,?,?,?,?,?,?) ON CONFLICT DO NOTHING',values).rowcount:
        raise ValueError('Duplicate ISBN '+values[0])
    db.executemany('INSERT INTO copies VALUES(?,?,?)',[(values[0],i,int(i<=free)) for i in range(1,count+1)])
    return count

@app.route('/admin/catalog',methods=['GET','POST'])
def catalog():
    if g.user['role']!='admin':
        abort(403)
    data=request.form
    isbn=request.values.get('id','')
    action=data.get('action')
    try:
        with connect() as db:
            if request.method=='GET':
                return [dict(c) for c in db.execute('SELECT * FROM copies WHERE isbn=? ORDER BY number',(isbn,))]
            db.execute('BEGIN IMMEDIATE')
            if action=='import':
                titles=total=0
                for n,row in read_import(request.files['file']):
                    try:
                        total+=add_title(db,row)
                        if total>100000:
                            raise ValueError('Limit each import to 100,000 copies.')
                    except ValueError as e:
                        raise ValueError(f'Row {n}: {e}. No books imported.')
                    titles+=1
                if not titles:
                    raise ValueError('The file contains no books.')
                return dict(message=f'Imported {titles} titles and {total} copies.')
            if action=='add':
                add_title(db,data)
                return dict(message='Book added.')
            if not db.execute('SELECT 1 FROM books WHERE isbn=?',(isbn,)).fetchone():
                raise ValueError('Book no longer exists.')
            if action in ('edit','delete') and (action=='delete' or metadata(data)[0]!=isbn):
                if db.execute('SELECT 1 FROM loans WHERE isbn=? AND returned IS NULL',(isbn,)).fetchone():
                    raise ValueError('Return all loans before deleting a book or changing its ISBN.')
            if action=='edit':
                db.execute('SET CONSTRAINTS ALL DEFERRED' if database_url else 'PRAGMA defer_foreign_keys=ON')
                values=metadata(data)
                db.execute('UPDATE books SET isbn=?,title=?,author=?,publisher=?,edition=?,subject=?,topics=? WHERE isbn=?',(*values,isbn))
                db.execute('UPDATE copies SET isbn=? WHERE isbn=?',(values[0],isbn))
            elif action=='delete':
                db.execute('DELETE FROM copies WHERE isbn=?',(isbn,))
                db.execute('DELETE FROM books WHERE isbn=?',(isbn,))
            elif action=='more':
                start=db.execute('SELECT coalesce(max(number),0) FROM copies WHERE isbn=?',(isbn,)).fetchone()[0]
                count=int(data['count'])
                if not 1<=count<=500:
                    raise ValueError('Add 1–500 copies at a time.')
                db.executemany('INSERT INTO copies VALUES(?,?,1)',[(isbn,start+i+1) for i in range(count)])
            elif action=='remove':
                if db.execute('SELECT count(*) FROM copies WHERE isbn=?',(isbn,)).fetchone()[0]<=1:
                    raise ValueError('Keep one copy or delete the book.')
                if not db.execute('DELETE FROM copies WHERE isbn=? AND number=? AND available=1',(isbn,data['number'])).rowcount:
                    raise ValueError('Copy missing or still issued.')
            elif action in ('issue','return'):
                circulate(db,action,isbn,data)
                return dict(message='Book issued.' if action=='issue' else 'Book returned.')
            else:
                abort(400)
            return dict(message='Book deleted.' if action=='delete' else 'Changes saved.')
    except sqlite3.IntegrityError:
        return dict(error='That ISBN is already in the catalog.'),409
    except ValueError as e:
        return dict(error=str(e)),400

def circulate(db,action,isbn,data):
    today=date.today()
    number=data.get('number','')
    staff=g.user['id']
    if action=='issue':
        member=db.execute("SELECT id FROM enabled_users WHERE id=? AND role IN ('student','faculty')",
                          (data.get('borrower','').strip(),)).fetchone()
        if not member:
            raise ValueError('Select a registered student or faculty member.')
        try:
            due=date.fromisoformat(data.get('due',''))
        except ValueError:
            raise ValueError('Select a valid due date.')
        if due<today:
            raise ValueError('Choose today or a future date.')
        if not db.execute('UPDATE copies SET available=0 WHERE isbn=? AND number=? AND available=1',
                          (isbn,number)).rowcount:
            raise ValueError('This copy is no longer available.')
        db.execute("""INSERT INTO loans(isbn,number,title,borrower,issued,due,issued_by)
                      SELECT isbn,?,title,?,?,?,? FROM books WHERE isbn=?""",
                   (number,member['id'],today.isoformat(),due.isoformat(),staff,isbn))
    else:
        loan=db.execute('SELECT id FROM loans WHERE isbn=? AND number=? AND returned IS NULL',
                        (isbn,number)).fetchone()
        if str(loan['id'] if loan else '')!=data.get('loan',''):
            raise ValueError('Loan changed. Refresh and check the borrower.')
        if not db.execute('UPDATE copies SET available=1 WHERE isbn=? AND number=? AND available=0',
                          (isbn,number)).rowcount:
            raise ValueError('This copy is already available.')
        if loan:
            db.execute('UPDATE loans SET returned=?,returned_by=? WHERE id=?',
                       (today.isoformat(),staff,loan['id']))

@app.get('/loans')
def loans():
    admin=g.user['role']=='admin'
    today=date.today()
    with connect() as db:
        rows=db.execute("""SELECT l.id,l.isbn,l.title,l.number,l.borrower,l.issued,l.due,l.returned,u.name,u.role
            FROM loans l JOIN users u ON u.id=l.borrower WHERE ? OR l.borrower=?
            ORDER BY l.returned IS NOT NULL,l.returned DESC,l.due,l.id DESC""",(admin,g.user['id']))
        records=[dict(r) for r in rows]
        if admin:
            records.extend(dict(r) for r in db.execute(
                "SELECT *,NULL id,'Archived' borrower,'Deleted member' name FROM past_loans"))
            records.sort(key=lambda x:x['returned'] or '9999-12-31',reverse=True)
        members=[dict(r) for r in db.execute("SELECT id,name,role FROM enabled_users WHERE role!='admin' ORDER BY name")] if admin else []
    return dict(records=records,members=members,today=today.isoformat(),defaultDue=(today+timedelta(days=14)).isoformat())


@app.route('/admin/requests',methods=['GET','POST'])
def faculty_requests():
    if g.user['role']!='admin':
        abort(403)
    with connect() as db:
        if request.method=='GET':
            return [dict(row) for row in db.execute(
                'SELECT request_id,id,name,department,submitted FROM faculty_requests ORDER BY request_id')]
        decision=request.form.get('decision')
        if decision not in ('approve','reject'):
            abort(400)
        db.execute('BEGIN IMMEDIATE')
        rid=request.form['request_id']
        row=db.execute('SELECT * FROM faculty_requests WHERE request_id=?',(rid,)).fetchone()
        if not row:
            flash('Another administrator already reviewed this request.')
        else:
            if decision=='approve':
                if db.execute('SELECT 1 FROM users WHERE id=?',(row['id'],)).fetchone():
                    flash('An account already exists for this ID. Review the pending request.')
                    return redirect('/admin')
                db.execute("INSERT INTO users VALUES(?,?,?,'faculty',?)",
                           (row['id'],row['name'],row['department'],row['password_hash']))
            db.execute('DELETE FROM faculty_requests WHERE request_id=?',(rid,))
            flash(row['name']+(' was approved.' if decision=='approve' else ' was declined.'))
    return redirect('/admin')

from flask import send_file
from reports import snapshot, export_pdf, export_excel

@app.route('/admin/members',methods=['GET','POST'])
def manage_members():
    with connect() as db:
        if request.method=='GET':
            return [dict(r) for r in db.execute("""
                SELECT u.id,u.name,u.department,u.role,coalesce(s.blocked,0) blocked,
                       count(l.id) borrowed, count(l.id)-count(l.returned) active
                FROM users u LEFT JOIN access_state s ON u.id=s.id
                LEFT JOIN loans l ON u.id=l.borrower
                WHERE u.role IN ('student','faculty') GROUP BY u.id,s.blocked ORDER BY u.rowid DESC""")]
        db.execute('BEGIN IMMEDIATE')
        member=db.execute("SELECT id,role FROM users WHERE id=? AND role IN ('student','faculty')",
                          (request.form['id'],)).fetchone()
        if not member:
            abort(404)
        uid=member['id']
        action=request.form['action']
        if action=='edit':
            name=request.form['name'].strip()
            dept=request.form['department'].strip()
            if not 1<=len(name)<=70 or not 1<=len(dept)<=80:
                return dict(error='Enter a name and department.'),400
            db.execute('UPDATE users SET name=?, department=? WHERE id=?',(name,dept,uid))
        elif action in ('block','unblock','delete'):
            if action=='delete':
                if db.execute('SELECT 1 FROM loans WHERE borrower=? AND returned IS NULL',(uid,)).fetchone():
                    return dict(error='Return all outstanding books before deleting this account.'),409
                db.execute('''INSERT INTO past_loans SELECT isbn,title,number,issued,due,returned,?
                              FROM loans WHERE borrower=?''',(member['role'],uid))
                db.execute('DELETE FROM loans WHERE borrower=?',(uid,))
                db.execute('DELETE FROM users WHERE id=?',(uid,))
                db.execute('INSERT INTO storage_keys VALUES(?,?) ON CONFLICT(id) DO UPDATE SET generation=excluded.generation',(uid,secrets.token_hex(12)))
            db.execute('''INSERT INTO access_state(id,blocked,version) VALUES(?,?,1)
                       ON CONFLICT(id) DO UPDATE SET blocked=excluded.blocked,version=access_state.version+1''',
                       (uid,int(action=='block')))
        else:
            abort(400)
    return dict(ok=True)

@app.get('/admin/reports/<kind>')
def report(kind):
    with connect() as db:
        db.execute('BEGIN')
        data=snapshot(db,date.today())
    if kind=='summary':
        return data
    if kind not in ('pdf','xlsx'):
        abort(404)
    output=export_pdf(data) if kind=='pdf' else export_excel(data)
    return send_file(output,as_attachment=True,download_name=f"Folio-{data['date']}.{kind}")
