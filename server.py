import os,json,time,secrets,threading,io,math,urllib.parse
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import qrcode
from qrcode.image.svg import SvgPathImage
ROOT=Path(__file__).parent
TARGETS=[10,21,17,7]
now=lambda:time.monotonic_ns()/1e6
key=os.environ.get('HOST_KEY') or secrets.token_urlsafe(24)
lock=threading.RLock()
g={'generation':secrets.token_hex(8),'capacity':2,'round':-1,'phase':'lobby','start':None,'players':{},'tokens':{},'results':{},'history':[],'live':False}
def finish():
    if g['phase']=='active':
        g['history'].append({'round':g['round'],'target':TARGETS[g['round']],'results':dict(g['results'])})
        g['phase']='reveal'
def tick():
    if g['phase']=='active' and now()>g['start']+60000: finish()
def require(ok,msg):
    if not ok: raise ValueError(msg)
def action(d):
    c=d.get('cmd')
    if c=='capacity':
        v=int(d['value']);require(g['phase']=='lobby' and v in (2,3) and len(g['players'])<=v,'Нельзя изменить число участников');g['capacity']=v
    elif c=='start':
        require(g['phase'] in ('lobby','reveal') and g['round']<3 and len(g['players'])==g['capacity'],'Дождитесь всех участников')
        g.update(round=g['round']+1,phase='active',start=now()+4200,results={})
    elif c=='finish':
        require(g['phase']=='active' and now()>=g['start'],'Раунд ещё не начался');finish()
    elif c in ('restart','reset'):
        g.update(round=-1,phase='lobby',start=None,results={},history=[])
        if c=='reset':g.update(players={},tokens={},generation=secrets.token_hex(8))
    elif c=='remove':
        require(g['phase']=='lobby','Удаление только в лобби');g['players'].pop(d.get('id'),None);g['tokens'].pop(d.get('id'),None)
    elif c=='live':g['live']=bool(d.get('value'))
    else:raise ValueError('Неизвестная команда')
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def base(self):
        public=os.getenv('PUBLIC_URL','').strip().rstrip('/')
        if public:return public
        domain=os.getenv('RAILWAY_PUBLIC_DOMAIN')
        return 'https://'+domain if domain else ('https://' if self.headers.get('X-Forwarded-Proto')=='https' else 'http://')+self.headers.get('Host','localhost')
    def send(self,data,typ='application/json; charset=utf-8',status=200):
        if isinstance(data,dict):data=json.dumps(data,ensure_ascii=False).encode()
        if isinstance(data,str):data=data.encode()
        self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data)
    def do_GET(self):
        p=urllib.parse.urlsplit(self.path).path
        if p=='/health':return self.send({'ok':True})
        if p=='/api/state':
            with lock:
                tick();r=g['round'];data={k:v for k,v in g.items() if k not in ('tokens','players','results')}
                data.update(players=[{'id':i,'name':n,'done':i in g['results']} for i,n in g['players'].items()],results=g['results'] if g['phase']=='reveal' else {},target=TARGETS[r] if r>=0 else None,targets=TARGETS,serverNow=now(),joinUrl=self.base()+'/play')
                return self.send(data)
        if p in ('/favicon.png','/favicon.ico'):return self.send((ROOT/'static/favicon.png').read_bytes(),'image/png')
        if p in ('/dock-icon.png','/apple-touch-icon.png'):return self.send((ROOT/'static/dock-icon.png').read_bytes(),'image/png')
        if p=='/manifest.webmanifest':return self.send((ROOT/'static/manifest.webmanifest').read_bytes(),'application/manifest+json; charset=utf-8')
        if p=='/qr.svg':
            f=io.BytesIO();qrcode.make(self.base()+'/play',image_factory=SvgPathImage).save(f);return self.send(f.getvalue(),'image/svg+xml')
        if p=='/':return self.send((ROOT/'static/hub.html').read_bytes(),'text/html; charset=utf-8')
        if p=='/hub.js':return self.send((ROOT/'static/hub.js').read_bytes(),'application/javascript; charset=utf-8')
        if p in ('/host','/screen','/play'):return self.send((ROOT/'static/index.html').read_bytes(),'text/html; charset=utf-8')
        if p in ('/app.js','/style.css'):return self.send((ROOT/'static'/p[1:]).read_bytes(),'application/javascript; charset=utf-8' if p.endswith('.js') else 'text/css; charset=utf-8')
        return self.send({'error':'Не найдено'},status=404)
    def do_POST(self):
        p=urllib.parse.urlsplit(self.path).path
        try:
            n=int(self.headers.get('Content-Length',0));require(0<=n<=8192,'Некорректный запрос');d=json.loads(self.rfile.read(n));require(isinstance(d,dict),'Некорректный запрос')
            with lock:
                tick()
                if p=='/api/auth':
                    if not secrets.compare_digest(self.headers.get('X-Host-Key',''),key):return self.send({'error':'Нет доступа ведущего'},status=403)
                    return self.send({'ok':True})
                if p=='/api/host':
                    if not secrets.compare_digest(self.headers.get('X-Host-Key',''),key):return self.send({'error':'Нет доступа ведущего'},status=403)
                    action(d);return self.send({'ok':True})
                if p=='/api/join':
                    name=str(d.get('name','')).strip()[:28];require(name,'Введите имя');require(g['phase']=='lobby' and len(g['players'])<g['capacity'],'Все места заняты или игра началась')
                    i=secrets.token_hex(8);t=secrets.token_urlsafe(24);g['players'][i]=name;g['tokens'][i]=t;return self.send({'id':i,'token':t,'generation':g['generation']})
                if p=='/api/press':
                    i=d.get('id');require(i in g['players'] and d.get('generation')==g['generation'] and secrets.compare_digest(str(d.get('token','')),g['tokens'].get(i,'')),'Войдите снова')
                    require(d.get('round')==g['round'],'Раунд изменился')
                    if i in g['results']:return self.send({'ok':True,'ms':g['results'][i]})
                    require(g['phase']=='active','Раунд завершён');e=float(d['elapsed']);lat=now()-g['start'];require(math.isfinite(e) and 0<=e<=lat+250 and lat>=-100 and lat-e<15000,'Не удалось подтвердить время')
                    g['results'][i]=round(e)
                    if len(g['results'])==len(g['players']):finish()
                    return self.send({'ok':True,'ms':g['results'][i]})
                return self.send({'error':'Не найдено'},status=404)
        except (ValueError,TypeError,KeyError,OverflowError) as e:return self.send({'error':str(e)},status=400)
if __name__=='__main__':
    port=int(os.environ.get('PORT','8765'))
    print('Server listening on',port,flush=True)
    ThreadingHTTPServer(('0.0.0.0',port),Handler).serve_forever()
