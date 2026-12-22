"""Australian public-source change register. Python 3.11+, standard library."""
import archive
import argparse,csv,hashlib,http.client,json,re,sqlite3,time,urllib.robotparser
from datetime import datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
SOURCES=json.loads((ROOT/'references/sources.json').read_text(encoding='utf8'))
AGENT='AUConstructionWatch'
class Evidence(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text=[]
        self.hidden=0
    def handle_starttag(self,t,a):
        if t in ('script','style','noscript','svg'):self.hidden+=1
        if t=='a' and not self.hidden:
            link=dict(a).get('href') or ''
            if re.search(r'pdf|docx|version|inforce|amend|current|repeal',link,re.I):self.text.append(link)
    def handle_endtag(self,t):
        if t in ('script','style','noscript','svg'):self.hidden=max(0,self.hidden-1)
    def handle_data(self,d):
        if not self.hidden:self.text.append(d)
def digest(html):
    p=Evidence();p.feed(html)
    txt=' '.join(' '.join(p.text).split())
    if len(txt)<400 or re.search(r'access denied|verify you are human|captcha challenge|page not found',txt,re.I):
        raise ValueError('unverified page')
    return hashlib.sha256(txt.encode()).hexdigest()
def get(host,path,limit,fmt=None):
    conn=http.client.HTTPSConnection(host,timeout=15)
    try:
        conn.request('GET',path,headers={'User-Agent':AGENT+'/1.0','Accept':archive.TYPES.get(fmt,'text/html,text/plain')})
        r=conn.getresponse()
        if r.status==404 and path=='/robots.txt':return ''
        if r.status!=200:raise ValueError('HTTP '+str(r.status))
        if r.headers.get_content_type() not in ((archive.TYPES[fmt],'application/octet-stream') if fmt else ('text/html','text/plain')):raise ValueError('unsupported format')
        b=r.read(limit+1)
        if len(b)>limit:raise ValueError('response too large')
        return b if fmt else b.decode('utf8','replace')
    finally:conn.close()
def fetch(url,hosts,fmt=None):
    u=urlsplit(url);host=u.hostname
    if u.scheme!='https' or (not host or not (host.endswith('.gov.au') or host in ('www.sydneywater.com.au','www.onrsr.com.au'))) or u.netloc!=host:raise ValueError('host outside allowlist')
    if host not in hosts:
        hosts[host]=None
        rp=urllib.robotparser.RobotFileParser()
        rp.parse(get(host,'/robots.txt',500000).splitlines())
        hosts[host]=(rp,time.monotonic())
    if not hosts[host]:raise ValueError('robots unavailable')
    rp,last=hosts[host]
    if not rp.can_fetch(AGENT,url):raise ValueError('manual review only')
    delay=max(5,rp.crawl_delay(AGENT) or 0)
    rate=rp.request_rate(AGENT)
    if rate:delay=max(delay,rate.seconds/max(1,rate.requests))
    if delay>60:raise ValueError('manual schedule required')
    time.sleep(max(0,last+delay-time.monotonic()))
    try:return get(host,u.path+('?'+u.query if u.query else ''),archive.LIMIT if fmt else 6000000,fmt)
    finally:hosts[host]=(rp,time.monotonic())
def record(db,r,value,error='',commit=True):
    old=db.execute("select digest from events where source=? and url=? and digest is not null order by id desc limit 1",(r['id'],r['url'])).fetchone()
    status='FAILED' if value is None else 'BASELINE' if not old else 'UNCHANGED' if old[0]==value else 'CHANGED'
    db.execute('insert into events(at,source,area,title,url,status,digest,previous,error) values(?,?,?,?,?,?,?,?,?)',
        (datetime.now(timezone.utc).isoformat(),r['id'],r['area'],r['name'],r['url'],status,value,old[0] if old else None,error))
    if commit:db.commit()
    return status
def export(db,folder):
    archive.export(db,folder)
    for name,where in [('report','id in (select max(id) from events group by source)'),('review',"status!='UNCHANGED' and note is null")]:
        cur=db.execute('select * from events where '+where+' order by id desc')
        with (folder/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow([v[0] for v in cur.description])
            for row in cur:w.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v for v in row])
def init(folder):
    folder.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(folder/'watch.sqlite')
    db.execute('create table if not exists events(id integer primary key,at,source,area,title,url,status,digest,previous,error,note,reviewed)')
    archive.init(db)
    return db
ERRORS=(OSError,ValueError,http.client.HTTPException)
def run(db,folder,rows,download=False,pages=False,reader=fetch):
    hosts={};failed=False
    for r in rows:
        formats=r.get('formats',[]) if download else []
        try:
            html=reader(r['url'],hosts)
            status=record(db,r,digest(html))
        except ERRORS as e:
            status=record(db,r,None,str(e)[:150]);failed=True;html=None
        print(r['id'],status,flush=True)
        for fmt in formats+(['txt'] if pages else []):
            try:
                if html is None:raise ValueError('Source page unavailable')
                if fmt=='txt':
                    parser=Evidence();parser.feed(html)
                    url=r['url'];b='\n'.join(t.strip() for t in parser.text if t.strip()).encode()
                else:
                    url=archive.discover(r,html,fmt)
                    b=reader(url,hosts,fmt)
                status=archive.save(db,folder,r,url,fmt,b,record)
            except ERRORS as e:
                status=record(db,dict(r,id=r['id']+'-'+fmt),None,str(e)[:150]);failed=True
            print(r['id'],fmt,status,flush=True)
    return failed
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--area',action='append',choices=sorted({x['area'] for x in SOURCES}))
    p.add_argument('--download',action='store_true',help='Archive eligible publisher PDF/DOCX files')
    p.add_argument('--archive-pages',action='store_true',help='Save page text only where authorised')
    p.add_argument('--list',action='store_true')
    p.add_argument('--data',type=Path,default=Path.home()/'.au-construction-watch')
    p.add_argument('--import-file',type=Path,help='Archive an authorised local PDF or DOCX')
    p.add_argument('--source',choices=[r['id'] for r in SOURCES])
    p.add_argument('--ack',type=int);p.add_argument('--note')
    a=p.parse_args();rows=[r for r in SOURCES if not a.area or r['area'] in a.area]
    if a.source:rows=[r for r in rows if r['id']==a.source]
    if not rows:p.error('No matching sources')
    if a.list:
        for r in rows:print(r['id'],r['area'],r['name'],r['url'],r.get('formats',[]))
        return 0
    if a.data.resolve().is_relative_to(ROOT):p.error('Use a private data folder outside the skill.')
    db=init(a.data);hosts={};failed=False
    if a.import_file:
        if not a.source or a.ack is not None:p.error('Use --source ID with --import-file')
        fmt=a.import_file.suffix.lower().lstrip('.')
        if fmt not in archive.TYPES:p.error('Use PDF or DOCX')
        with a.import_file.open('rb') as file:b=file.read(archive.LIMIT+1)
        print(archive.save(db,a.data,rows[0],'Manual import',fmt,b,record))
    elif a.ack is not None:
        if not (a.note or '').strip():p.error('Supply a review note')
        with db:
            if not db.execute("update events set note=?,reviewed=? where id=? and note is null and status!='UNCHANGED'",(a.note,datetime.now(timezone.utc).isoformat(),a.ack)).rowcount:p.error('No pending event')
    else:
        failed=run(db,a.data,rows,a.download,a.archive_pages)
    export(db,a.data);db.close()
    return 2 if failed else 0
if __name__=='__main__':raise SystemExit(main())
