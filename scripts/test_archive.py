import io,tempfile,unittest,zipfile
from contextlib import redirect_stdout
from pathlib import Path
import archive,watch
class ArchiveTest(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder,redirect_stdout(io.StringIO()):
            root=Path(folder);db=watch.init(root)
            row=watch.SOURCES[0]
            doc=io.BytesIO()
            with zipfile.ZipFile(doc,'w') as z:
                for k in ['[Content_Types].xml','word/document.xml']:z.writestr(k,'<sample/>')
            def mock(url,hosts,fmt=None):
                if fmt=='docx':return doc.getvalue()
                if fmt=='pdf':return pdf
                return 'text '*110+''.join('<a href="/sites/default/files/file.'+f+'">Download '+f.upper()+'</a>' for f in ['pdf','docx'])
            for pdf in (b'%PDF-1.6\nfirst\n%%EOF',b'%PDF-1.6\nfirst\n%%EOF',b'error',b'%PDF-1.6\nsecond\n%%EOF'):
                watch.run(db,root,[row],True,True,mock)
            watch.export(db,root)
            self.assertEqual(len(list(root.rglob('*.docx'))),1)
            self.assertEqual(len(list(root.rglob('*.txt'))),1)
            self.assertEqual(len(list(root.rglob('*.pdf'))),2)
            events=db.execute("select status,previous,digest from events where source='AU01-pdf' order by id").fetchall()
            self.assertEqual([x[0] for x in events],['BASELINE','UNCHANGED','FAILED','CHANGED'])
            self.assertEqual(events[-1][1],events[0][2])
            self.assertEqual(db.execute('select count(*) from archives').fetchone()[0],11)
            self.assertEqual(archive.save(db,root,row,'Manual import','docx',doc.getvalue(),watch.record),'UNCHANGED')
            self.assertIn('CHANGED',(root/'archive.csv').read_text())
            db.close()
    def test_rejections(self):
        for link in ('https://example.com/test.pdf','http://www.safeworkaustralia.gov.au/sites/default/files/x.pdf'):
            with self.assertRaises(ValueError):archive.discover(watch.SOURCES[0],'<a href="'+link+'">Download PDF</a>','pdf')
        with self.assertRaises(ValueError):archive.validate(b'fake','docx')
if __name__=='__main__':unittest.main()
