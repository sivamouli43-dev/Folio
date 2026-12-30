from app import app, Document, pymupdf, io
import unittest

class TestCatalog(unittest.TestCase):
    def test_uploads(self):
        client=app.test_client()
        text='Unit I: Sorting\nUnit II: Neural Networks'
        pdf=pymupdf.open()
        pdf.new_page().insert_text((30,50),text)
        word=Document()
        word.add_paragraph(text)
        buf=io.BytesIO()
        word.save(buf)
        for ext,data in [('pdf',pdf.tobytes()),('docx',buf.getvalue()),('txt',text.encode())]:
            units=client.post('/match',data={'file':(io.BytesIO(data),'course.'+ext)}).json
            self.assertEqual(units[0]['books'][0]['title'],'Introduction to Algorithms')
            self.assertTrue(any(b['free']==0 for b in units[1]['books']))
        self.assertEqual(client.post('/match',data={'file':(io.BytesIO(b'bad'),'x.pdf')}).status_code,400)
