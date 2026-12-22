import tempfile,unittest
from pathlib import Path
import watch
class Checks(unittest.TestCase):
    def test_events(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);db=watch.init(root);r=watch.SOURCES[0]
            self.assertEqual([watch.record(db,r,v) for v in ['a','a',None,'b','b']],['BASELINE','UNCHANGED','FAILED','CHANGED','UNCHANGED'])
            watch.export(db,root)
            self.assertIn('CHANGED',(root/'review.csv').read_text())
            self.assertEqual(db.execute('select previous from events where id=4').fetchone()[0],'a')
            db.close()
    def test_changes(self):
        a='<p>'+'hello '*100+'</p>'
        self.assertEqual(watch.digest(a),watch.digest(a+'<script>noise</script>'))
        self.assertNotEqual(watch.digest(a),watch.digest(a+'<a href="v2.pdf">file</a>'))
        with self.assertRaises(ValueError):watch.digest('unavailable')
    def test_register(self):
        self.assertEqual(len({r['id'] for r in watch.SOURCES}),len(watch.SOURCES))
        for area in 'NSW VIC QLD NT SA WA ACT TAS Commonwealth'.split():
            self.assertGreaterEqual(sum(r['area']==area for r in watch.SOURCES),2)
        with self.assertRaises(ValueError):watch.fetch('https://example.com',{})
if __name__=='__main__':unittest.main()
