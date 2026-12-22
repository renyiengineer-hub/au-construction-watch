"""Private, append-only document snapshots and a per-source revision ledger."""
import csv,hashlib,io,os,re,tempfile,zipfile
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit

LIMIT=20_000_000
TYPES={'pdf':'application/pdf','docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}
SW_HOST='www.safeworkaustralia.gov.au'
class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.links=[];self.href=None
    def handle_starttag(self,t,a):
        if t=='a':self.href=dict(a).get('href');self.label=[]
    def handle_data(self,d):
        if self.href:self.label.append(d)
    def handle_endtag(self,t):
        if t=='a' and self.href:
            self.links.append((self.href,' '.join(self.label).lower()))
            self.href=None
def discover(row,html,fmt):
    parser=Links();parser.feed(html);urls=set()
    for link,label in parser.links:
        url=urljoin(row['url'],link).split('#')[0]
        u=urlsplit(url)
        if (u.scheme=='https' and u.netloc==SW_HOST and u.path.startswith(('/sites/default/files/','/system/files/'))
            and u.path.lower().endswith('.'+fmt) and re.search(r'download\s+'+fmt+r'\b',label)):
            urls.add(url)
    if len(urls)!=1:raise ValueError('No unique official '+fmt+' download. Inspect source manually.')
    return urls.pop()
def validate(b,fmt):
    if not b or len(b)>LIMIT:raise ValueError('Empty or oversized document')
    if fmt=='txt':return
    if fmt=='pdf':
        if not b.startswith(b'%PDF-') or b'%%EOF' not in b[-2048:]:raise ValueError('Invalid PDF signature')
        return
    if fmt!='docx':raise ValueError('Unsupported format')
    try:
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            members=z.infolist()
            if len(members)>2500 or sum(m.file_size for m in members)>60000000:raise ValueError('Expanded size limit')
            if any(m.flag_bits&1 or m.filename.lower().endswith(('vbaproject.bin','.exe')) for m in members):raise ValueError('Embedded executable or encryption')
            if 'word/document.xml' not in z.namelist() or '[Content_Types].xml' not in z.namelist() or z.testzip():raise ValueError('Incomplete DOCX')
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError) as exc:raise ValueError('Invalid DOCX') from exc
def init(db):
    db.execute('create table if not exists archives(event integer primary key,origin,filename,bytes)')
def save(db,folder,row,url,fmt,b,record):
    validate(b,fmt)
    sha=hashlib.sha256(b).hexdigest()
    safe=lambda x:re.sub('[^A-Za-z0-9_-]+','_',x)
    rel=Path('archive',safe(row['area']),safe(urlsplit(row['url']).hostname),safe(row['kind']),safe(row['id']),sha+'.'+fmt)
    target=folder/rel
    if not target.resolve().is_relative_to(folder.resolve()):raise ValueError('Outside archive')
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        if target.read_bytes()!=b:raise ValueError('Archive integrity mismatch. Inspect locally.')
    else:
        with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as f:
            temp=Path(f.name)
            f.write(b)
        try:os.replace(temp,target)
        finally:temp.unlink(missing_ok=True)
    item=dict(row,id=row['id']+'-'+fmt)
    with db:
        status=record(db,item,sha,commit=False)
        db.execute('insert into archives values(last_insert_rowid(),?,?,?)',(url,rel.as_posix(),len(b)))
    return status
def export(db,folder):
    result=db.execute("""select e.id,e.at,e.source,e.area,e.title,e.url,a.origin,e.status,e.digest,e.previous,a.filename,a.bytes
       from events e join archives a on a.event=e.id order by e.id desc""")
    with (folder/'archive.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['Event','UTC','Source','Area','Title','Publisher page','Retrieved URL','Status','SHA256','Prior SHA256','Relative file','Bytes'])
        for row in result:w.writerow(["'"+x if isinstance(x,str) and x.lstrip().startswith(('=','+','-','@')) else x for x in row])
