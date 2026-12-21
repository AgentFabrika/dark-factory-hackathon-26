"""Fabrika review host. Serves an allowlist, never an archive directory."""
from functools import lru_cache
from urllib.parse import urlsplit,parse_qs
import datetime as dt,gzip,hashlib,json,os,re,sqlite3,threading,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
HOME=Path(__file__).resolve().parent
DB=HOME/'review.db'
THROTTLE={}
lock=threading.Lock()
os.umask(0o077)
def db():
    conn=sqlite3.connect(DB,timeout=4)
    conn.execute('create table if not exists notes(board text,id text,stamp text,body text,primary key(board,id))')
    return conn
def stamp():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def enc(v):return json.dumps(v,ensure_ascii=False).encode()
VIEW=r'(ata|irem|lab-[a-z0-9][a-z0-9-]{0,27})'
def versions():
    result={}
    for p in sorted((HOME/'www/channels').glob('*.json')):
        if re.fullmatch(VIEW,p.stem):
            history=json.loads(p.read_bytes())
            if history:result[p.stem]=history
    return result
@lru_cache(maxsize=14)
def load_page(p,mtime):
    body=p.read_bytes()
    return (body,gzip.compress(body,compresslevel=6),re.search(br'name="build" content="(\w+)"',body)[1].decode())
def current(key='ata',rev=None,views=None):
    history=(versions() if views is None else views).get(key,[])
    if history:
        selected=next((r for r in history if r['sha']==rev),None) if rev else history[0]
        if not selected or not re.fullmatch('[a-f0-9]{40}',selected['sha']):return None
        p=HOME/'www/builds'/(selected['sha']+'.html')
    elif key=='ata' and not rev:p=HOME/'www/index.html'
    else:return None
    return load_page(p,p.stat().st_mtime_ns)
class Handler(BaseHTTPRequestHandler):
    server_version='Fabrika'
    def log_message(self,*args):pass
    def out(self,code,data=b'',mime='application/json',zip_=False):
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Robots-Tag','noindex, nofollow')
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data: blob:; font-src data:; connect-src 'self'; frame-src 'self' blob:; base-uri 'none'; frame-ancestors 'self'; form-action 'none'")
        if zip_:self.send_header('Content-Encoding','gzip')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        if self.command!='HEAD':self.wfile.write(data)
    def key(self):
        k=self.headers.get('X-Fabrika-Review','')
        if re.fullmatch('[a-f0-9]{48}',k):return hashlib.sha256(k.encode()).hexdigest()
    def do_HEAD(self):self.do_GET()
    def do_GET(self):
        p=self.path.split('?',1)[0]
        q=parse_qs(urlsplit(self.path).query)
        view=re.fullmatch('/'+VIEW+'/?',p)
        if view or p in ('/','/index.html','/Fabrika.html'):
            page=current(view[1] if view else 'ata',q.get('rev',[None])[0])
            if not page:return self.out(404)
            html,packed,rev=page
            z='gzip' in self.headers.get('Accept-Encoding','')
            return self.out(200,packed if z else html,'text/html',z)
        if p=='/revision':
            views=versions()
            return self.out(200,enc({'build':current(views=views)[2],'views':views,'tasks':json.loads((HOME/'tasks.json').read_bytes())}))
        if p=='/notes':
            if not (key:=self.key()):return self.out(403)
            with db() as c:
                v=[dict(json.loads(body),at=t) for t,body in c.execute('select stamp,body from notes where board=? order by rowid',(key,))]
            return self.out(200,enc(v))
        if p=='/favicon.ico':return self.out(204)
        self.out(404)
    def do_POST(self):
        if self.path!='/notes' or not (key:=self.key()):return self.out(403)
        if self.headers.get('Origin') not in ('https://fabrika.colak.sh','http://127.0.0.1:18476'):return self.out(403)
        if self.headers.get_content_type()!='application/json':return self.out(415)
        try:
            n=int(self.headers.get('Content-Length',''))
            if not 0<n<5000:return self.out(413)
            self.connection.settimeout(4)
            a=json.loads(self.rfile.read(n))
            if not isinstance(a,dict):raise ValueError
            item={k:str(a[k])[:limit] for k,limit in [('id',40),('by',32),('note',1200),('target',100),('v',14),('view',100),('label',110)]}
            if not re.fullmatch('[0-9a-f]{20,40}',item['id']) or not item['note'].strip():raise ValueError
            for axis in ['x','y']:
                item[axis]=float(a[axis])
                if not 0<=item[axis]<=1:raise ValueError
            body=enc(item).decode()
        except (ValueError,TypeError,KeyError,OSError):return self.out(400)
        with lock:
            now=time.monotonic()
            for k in (key,'all'):
                THROTTLE[k]=[v for v in THROTTLE.get(k,[]) if v>now-60]
                if len(THROTTLE[k])>=(40 if k==key else 160):return self.out(429)
                THROTTLE[k].append(now)
            if len(THROTTLE)>512:
                for k,v in list(THROTTLE.items()):
                    if not v or v[-1]<now-60:THROTTLE.pop(k)
            with db() as c:
                if DB.stat().st_size>32*1024*1024 or c.execute('select count(*) from notes where board=?',(key,)).fetchone()[0]>=300:return self.out(429)
                c.execute('insert or ignore into notes values(?,?,?,?)',(key,item['id'],stamp(),body))
        self.out(201,b'{}')
if __name__=='__main__':
    current()
    ThreadingHTTPServer(('127.0.0.1',18476),Handler).serve_forever()
