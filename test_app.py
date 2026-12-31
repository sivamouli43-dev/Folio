import os
# Never run destructive fixtures against a configured deployment database.
for key in ("DATABASE_URL", "FOLIO_NEON", "FOLIO_PRODUCTION", "RENDER", "FOLIO_DATA_DIR", "FOLIO_ADMIN_PASSWORD"):
    os.environ.pop(key, None)
from app import app, Document, pymupdf, io
import unittest

class TestCatalog(unittest.TestCase):
    def setUp(self):
        import app as backend
        import tempfile
        from pathlib import Path
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        original=backend.db_path
        self.addCleanup(setattr,backend,'db_path',original)
        source=backend.connect()
        backend.db_path=Path(folder.name)/'test.sqlite'
        with backend.connect() as db:
            source.backup(db)
            db.execute('DELETE FROM loans')
            db.execute('DELETE FROM users')
            db.execute("INSERT INTO users VALUES('ST101','Alex','Science','student','unused')")
        source.close()

    def test_registration(self):
        c=app.test_client()
        self.assertEqual(c.get('/books').status_code,401)
        c.get('/')
        with c.session_transaction() as sess:
            token=sess['csrf']
        data=dict(uid='TEST-123',name='Test Name',department='Math',role='admin',password='sample-password',csrf=token)
        self.assertEqual(c.post('/register',data=data).location,'/student')
        self.assertEqual(c.get('/admin').status_code,403)
        self.assertEqual(c.get('/faculty').status_code,403)
        with c.session_transaction() as sess:
            data['csrf']=sess['csrf']
        c.post('/logout',data=data)
        c.get('/')
        with c.session_transaction() as sess:
            data['csrf']=sess['csrf']
        self.assertIn(b'already registered',c.post('/register',data=data).data)
        self.assertIn(b'Check your role',c.post('/',data=data).data)
        data['role']='student'
        self.assertEqual(c.post('/',data=data).location,'/student')

    def test_uploads(self):
        client=app.test_client()
        with client.session_transaction() as sess:
            sess["uid"]="ST101"
            sess["csrf"]="test"
        text='Unit I: Sorting\nUnit II: Neural Networks'
        pdf=pymupdf.open()
        pdf.new_page().insert_text((30,50),text)
        word=Document()
        word.add_paragraph(text)
        buf=io.BytesIO()
        word.save(buf)
        for ext,data in [('pdf',pdf.tobytes()),('docx',buf.getvalue()),('txt',text.encode())]:
            units=client.post('/match',data={'csrf':'test','file':(io.BytesIO(data),'course.'+ext)}).json
            self.assertEqual(units[0]['books'][0]['title'],'Introduction to Algorithms')
            self.assertTrue(any(b['free']==0 for b in units[1]['books']))
        self.assertEqual(client.post('/match',data={'csrf':'test','file':(io.BytesIO(b'bad'),'x.pdf')}).status_code,400)

    def test_catalog(self):
        from app import connect,headers
        from openpyxl import Workbook
        from pathlib import Path
        import csv
        c=app.test_client()
        with c.session_transaction() as s:
            s.update(uid='ST101',csrf='test')
        def post(action,**kw):
            return c.post('/admin/catalog',data=dict(action=action,csrf='test',**kw))
        assert post('add').status_code==403
        with connect() as db:
            db.execute("UPDATE users SET role='admin'")
            db.execute("INSERT INTO users VALUES('FC2','Lee','Math','faculty','unused')")
        sample=Path('static/books.csv').read_bytes()
        row=list(csv.reader(sample.decode().splitlines()))[1]
        data=dict(zip(headers,row))
        uid=row[0]
        def check(action,**kw):
            r=post(action,**kw)
            assert r.status_code==200,r.data
        check('add',**data)
        check('edit',id=uid,**dict(data,title='Edited'))
        check('more',id=uid,count=2)
        check('issue',id=uid,number=1,borrower='FC2',due='2099-01-01')
        assert post('issue',id=uid,number=1,borrower='FC2',due='2099-01-01').status_code==400
        assert post('delete',id=uid).status_code==400
        loan=c.get('/loans').json['records'][0]['id']
        assert post('remove',id=uid,number=1).status_code==400
        check('return',id=uid,number=1,loan=loan)
        check('remove',id=uid,number=1)
        assert len(c.get('/admin/catalog?id='+uid).json)==4
        check('delete',id=uid)
        bad=sample+sample.splitlines()[1]
        assert post('import',file=(io.BytesIO(bad),'test.csv')).status_code==400
        check('import',file=(io.BytesIO(sample),'test.csv'))
        check('delete',id=uid)
        wb=Workbook()
        wb.active.append(headers)
        wb.active.append(row)
        buf=io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        check('import',file=(buf,'books.xlsx'))

    def test_semantic_retrieval(self):
        from semantic import recommend
        from app import books
        results=recommend('UNIT-I: cleaning messy datasets\nModule 2: CNN, Computer Vision',books())
        first=results[0]['books'][0]
        self.assertEqual(first['title'],'Python for Data Analysis')
        self.assertIn('Data cleaning',first['hits'])
        self.assertTrue(first['chapters'][0].startswith('Ch. 7'))
        self.assertEqual(results[1]['books'][0]['title'],'Deep Learning')
        for unit in results:
            scores=[book['score'] for book in unit['books']]
            self.assertEqual(scores,sorted(scores,reverse=True))
            self.assertTrue(all(0<=s<=100 for s in scores))

    def test_expanded_catalog(self):
        from collection_data import records
        from app import connect
        self.assertEqual(len({r[0] for r in records}),4993)
        self.assertEqual(len({r[7] for r in records}),4993)
        self.assertTrue(all(r[5] and len(r[6])>=4 for r in records))
        client=app.test_client()
        with connect() as db:
            db.execute("UPDATE users SET role='admin'")
            db.execute("DELETE FROM copies WHERE isbn=?",(records[0][0],))
        with client.session_transaction() as sess:
            sess.update(uid='ST101',csrf='test')
        data=dict(id=records[0][0],action='more',count=2,csrf='test')
        self.assertEqual(client.post('/admin/catalog',data=data).status_code,200)
        self.assertEqual(len(client.get('/admin/catalog?id='+data['id']).json),2)

    def test_faculty_review(self):
        from app import connect
        user=app.test_client()
        admin=app.test_client()
        with connect() as db:
            db.execute('DELETE FROM faculty_requests')
            db.execute("INSERT INTO users VALUES('A01','Admin','Library','admin','unused')")
        with admin.session_transaction() as s:
            s.update(uid='A01',csrf='review')
        with user.session_transaction() as s:
            s['csrf']='test'
        data=dict(uid='FAC22',role='faculty',name='Test',department='CS',password='sample-password',csrf='test')
        for decision in ('reject','approve'):
            self.assertEqual(user.post('/register',data=data).location,'/')
            self.assertIn(b'awaiting admin approval',user.post('/',data=data).data)
            with connect() as db:
                self.assertIsNone(db.execute("SELECT id FROM users WHERE id='FAC22'").fetchone())
            with user.session_transaction() as s:
                s['uid']='ST101'
            self.assertEqual(user.get('/admin/requests').status_code,403)
            with user.session_transaction() as s:
                s.pop('uid')
            req=admin.get('/admin/requests').json[0]
            self.assertNotIn('password_hash',req)
            result=admin.post('/admin/requests',data=dict(csrf='review',decision=decision,request_id=req['request_id']))
            self.assertEqual(result.location,'/admin')
            self.assertEqual(admin.get('/admin/requests').json,[])
        self.assertEqual(user.post('/',data=data).location,'/faculty')

    def test_control_and_reporting(self):
        from app import connect
        from openpyxl import load_workbook
        a=app.test_client()
        u=app.test_client()
        with connect() as db:
            db.execute("INSERT INTO users VALUES('A01','Admin','Library','admin','unused')")
            db.execute("DELETE FROM access_state")
        for client,uid in [(u,'ST101'),(a,'A01')]:
            with client.session_transaction() as sess:
                sess.update(uid=uid,csrf='test')
        def change(action,uid='ST101',**kw):
            return a.post('/admin/members',data=dict(csrf='test',id=uid,action=action,**kw))
        self.assertEqual(u.get('/admin/reports/pdf').status_code,403)
        self.assertEqual(u.get('/admin/members').status_code,403)
        self.assertEqual(change('delete','A01').status_code,404)
        self.assertEqual(change('edit',name='Student',department='Art').status_code,200)
        self.assertEqual(change('block').status_code,200)
        self.assertEqual(u.get('/loans').status_code,302)
        issue=dict(action='issue',id='9780262046305',number=1,borrower='ST101',due='2099-01-01',csrf='test')
        self.assertEqual(a.post('/admin/catalog',data=issue).status_code,400)
        self.assertEqual(change('unblock').status_code,200)
        self.assertEqual(u.get('/books').status_code,401)
        self.assertEqual(a.post('/admin/catalog',data=issue).status_code,200)
        self.assertEqual(change('delete').status_code,409)
        loan=a.get('/loans').json['records'][0]['id']
        issue.update(action='return',loan=loan)
        self.assertEqual(a.post('/admin/catalog',data=issue).status_code,200)
        before=a.get('/admin/reports/summary').json
        self.assertEqual(change('delete').status_code,200)
        self.assertEqual(a.get('/loans').json['records'][0]['name'],'Deleted member')
        info=a.get('/admin/reports/summary').json
        self.assertEqual(info['months'],before['months'])
        wb=load_workbook(io.BytesIO(a.get('/admin/reports/xlsx').data))
        self.assertEqual(dict(list(wb['Overview'].values)[1:]),info['stats'])
        self.assertEqual(len(wb['Categories']._charts),1)
        pdf=pymupdf.open(stream=a.get('/admin/reports/pdf').data,filetype='pdf')
        self.assertIn('Library report',pdf[0].get_text())
        self.assertIn(format(info['stats']['Total copies'],','),pdf[0].get_text())
