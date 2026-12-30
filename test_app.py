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
