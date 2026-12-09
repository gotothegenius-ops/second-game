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

# Wedding quiz: independent namespace, shares only the host secret and HTTP server.
QUIZ_QUESTIONS=json.loads("[[\"Germany\",\"What do guests traditionally break at a German Polterabend?\",[\"Mirrors\",\"Plates\",\"Chairs\",\"Wine glasses\"],1,\"The couple cleans up the broken porcelain together for good luck.\"],[\"India\",\"What do the bride's relatives hide from the groom in the Joota Chupai tradition?\",[\"His phone\",\"His wedding ring\",\"His jacket\",\"His shoes\"],3,\"The groom negotiates to get his shoes back.\"],[\"Spain\",\"What do guests sometimes cut into pieces and sell at a Spanish wedding?\",[\"The groom's tie\",\"The bride's veil\",\"The groom's jacket\",\"The wedding bouquet\"],0,\"Guests buy pieces of the tie to give money to the couple.\"],[\"Scotland\",\"What can friends cover the bride or groom with during the Scottish blackening tradition?\",[\"Flowers and perfume\",\"Gold paint\",\"Eggs and flour\",\"Rice and sugar\"],2,\"Friends cover the bride or groom with messy substances.\"],[\"Fiji\",\"What unusual traditional gift is associated with marriage in Fiji?\",[\"A shark's fin\",\"A whale's tooth\",\"A giant seashell\",\"A golden coconut\"],1,\"A whale's tooth, called a tabua, is a valued ceremonial gift.\"],[\"Czechia\",\"How do newlyweds traditionally eat soup at a Czech wedding?\",[\"With their eyes closed\",\"Standing back to back\",\"From separate bowls\",\"From one bowl with one spoon\"],3,\"Sharing one bowl and spoon represents cooperation.\"],[\"South Korea\",\"What wooden animal does the groom traditionally present to the bride's family in Korea?\",[\"A goose\",\"A tiger\",\"An elephant\",\"A horse\"],0,\"The goose symbolizes devotion and fidelity.\"],[\"\",\"What was question number three about? / О чём был третий вопрос?\",[\"Breaking plates / Разбивание тарелок\",\"Cutting the groom's tie / Разрезание галстука жениха\",\"Hiding the groom's shoes / Прятание туфель жениха\",\"A whale's tooth / Зуб кита\"],1,\"Question three was about the Spanish tradition of cutting and selling pieces of the groom's tie.\"],[\"Greece\",\"What might a Greek bride write on the soles of her wedding shoes?\",[\"Her husband's name\",\"The wedding date\",\"The names of her single friends\",\"Her favourite song\"],2,\"According to one version of the tradition, friends whose names fade may marry next.\"],[\"Denmark\",\"What do the groom's friends traditionally cut after the wedding dance in Denmark?\",[\"His hair\",\"His shirt sleeves\",\"His shoelaces\",\"His socks\"],3,\"Friends take off his shoes and cut the ends of his socks.\"],[\"Sweden\",\"In a playful Swedish wedding tradition, what may female guests do when the bride leaves the room?\",[\"Kiss the groom\",\"Steal the wedding cake\",\"Take the bride's seat\",\"Take the wedding bouquet\"],0,\"When the groom leaves, male guests may kiss the bride.\"]]")
QUIZ_HTML="<!doctype html><html lang=\"en\"><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>Wedding Quiz | Tamara & Christian</title><style>\n*{box-sizing:border-box}body{margin:0;background:#17241f;color:#f8edda;font:17px system-ui,sans-serif;min-height:100vh}main{max-width:980px;margin:auto;padding:28px 18px 50px}header{text-align:center;margin:15px 0 32px}small,.muted{color:#c6c5b7}h1{font:clamp(38px,6vw,78px) Georgia,serif;margin:12px 0;color:#e9d4a9}h2{font:clamp(24px,4vw,48px) Georgia,serif;margin:16px 0}h3{font-size:20px}button,input{font:inherit;border-radius:12px;padding:14px 18px}button{background:#e5cea0;color:#19251f;border:0;cursor:pointer;font-weight:650;margin:5px 0}button:disabled{opacity:.55;cursor:default}input{width:100%;background:#22362e;color:white;border:1px solid #8e9b86;margin:8px 0}section{border:1px solid #6c7967;border-radius:20px;padding:clamp(16px,3vw,30px);background:#203128;margin:14px 0}.options{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.option{background:#2d4438;color:#f8edda;border:1px solid #7a8a73;text-align:left;padding:20px;min-height:74px;font-size:clamp(17px,2.4vw,29px);width:100%;overflow-wrap:anywhere}.right{background:#c9dfac;color:#17241f}.chosen{outline:3px solid #e8c783}.timer{font-size:32px;font-variant-numeric:tabular-nums;color:#ead3a5}.line{display:flex;justify-content:space-between;gap:12px;align-items:center;margin:10px 0}.teams{display:flex;flex-wrap:wrap;gap:8px}.tag{border:1px solid #788d77;padding:8px 12px;border-radius:30px;overflow-wrap:anywhere}.wide{width:100%}#error{color:#ffb4a1;min-height:1.2em;text-align:center}#status{text-align:center;color:#e5cea0}.qr{display:block;width:min(240px,70vw);background:white;border-radius:10px;margin:12px auto}.center{text-align:center}.screen main{max-width:1300px}.screen .line{font-size:clamp(18px,2.8vw,35px)}a{color:#e5cea0}@media(max-width:600px){.options{grid-template-columns:1fr}main{padding-top:10px}.option{min-height:54px;padding:14px}.line{align-items:flex-start}} .qr-access{display:inline-flex;flex-direction:column;align-items:center;max-width:100%;margin:0 auto}.screen .qr-access .qr{width:min(380px,65vw,44vh)}.admin-entry{display:block;font-size:12px;line-height:20px;opacity:0;pointer-events:none;color:#c6c5b7;text-decoration:none;transition:opacity .15s}.qr-access:hover .admin-entry,.qr-access:focus-within .admin-entry{opacity:1;pointer-events:auto}.admin-entry:focus-visible{outline:2px solid #e5cea0;outline-offset:3px}.host-note{margin-top:20px;padding:16px;border:1px solid #d5bb87;border-radius:14px;background:#17241f}.host-note h3{margin:8px 0;color:#e5cea0}.host-note p{line-height:1.55;margin:10px 0}.host-note .note-en{font-size:clamp(18px,2.4vw,25px)}.host-note .note-ru{font-size:14px;color:#c6c5b7}.mobile-host-entry{display:none}.play .mobile-host-entry{display:block;text-align:center;margin:26px auto 0}.mobile-host-entry a{display:inline-block;padding:12px 16px;font-size:12px;color:#c6c5b7;text-decoration:underline;text-underline-offset:3px}</style><main><header><small>TAMARA &amp; CHRISTIAN</small><h1>Wedding Quiz</h1><p class=\"muted\">Wedding traditions around the world</p></header><div id=\"status\"></div><div id=\"error\" role=\"alert\"></div><div id=\"login\"></div><div id=\"view\"></div><footer class=\"mobile-host-entry\"><a href=\"/quiz/host\">Вход для ведущего</a></footer></main><script>\nconst mode=location.pathname.endsWith('/host')?'host':location.pathname.endsWith('/screen')?'screen':'play';\ndocument.body.classList.add(mode);const el=id=>document.getElementById(id);\nconst esc=s=>String(s??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c]));\nconst letters=['A','B','C','D'];let state=null,hostKey=sessionStorage.getItem('weddingHost')||sessionStorage.getItem('hostKey')||'',auth=false,team=null,busy=false,nameDraft='',signature='',lastSuccess=0,clockAt=0,clockRemaining=0;\ntry{if(mode==='play')team=JSON.parse(localStorage.getItem('weddingTeam')||'null')}catch(e){}\nfunction error(msg){el('error').textContent=msg||''}\nasync function request(path,data,headers={}){const opts={cache:'no-store',headers};if(data!==undefined){opts.method='POST';opts.headers={...headers,'Content-Type':'application/json'};opts.body=JSON.stringify(data)}const res=await fetch('/quiz/api/'+path,opts);const result=await res.json();if(!res.ok)throw Error(result.error||'Request failed');return result}\nfunction teamHeaders(){return team?{'X-Team-Token':team.token}:{}}\nasync function operate(fn){if(busy)return;busy=true;error('');try{await fn();signature='';await poll()}catch(e){error(e.message)}finally{busy=false}}\nfunction login(){operate(async()=>{hostKey=el('key').value;await request('auth',{}, {'X-Host-Key':hostKey});auth=true;sessionStorage.setItem('weddingHost',hostKey);el('login').innerHTML=''})}\nfunction join(){operate(async()=>{team=await request('join',{name:nameDraft});localStorage.setItem('weddingTeam',JSON.stringify(team))})}\nfunction vote(choice){operate(async()=>{await request('answer',{choice,round:state.round,generation:state.generation},teamHeaders())})}\nfunction cmd(command,value){if(command==='reset'&&!confirm('Reset the game and remove all teams?'))return;operate(()=>request('host',{command,value},{'X-Host-Key':hostKey}))}\nfunction ranking(s){return '<section><h2>'+ (s.phase==='finished'?'Final results':'Leaderboard')+'</h2>'+s.teams.map((t,i)=>'<div class=\"line\"><span>'+ (i+1)+'. '+esc(t.name)+'</span><b>'+t.score+' / '+s.totalQuestions+'</b></div>').join('')+'</section>'}\nfunction render(s){const host=mode==='host',play=mode==='play';if(host&&!auth){if(!el('key'))el('login').innerHTML='<section><h2>Host access</h2><input id=\"key\" type=\"password\" placeholder=\"Host key\"><button class=\"wide\" onclick=\"login()\">Sign in</button></section>';el('view').innerHTML='';return}\nlet out='';if(s.phase==='lobby'){if(play&&!s.me){out='<section><h2>Enter your team name</h2><input id=\"name\" maxlength=\"40\" placeholder=\"Team name\" value=\"'+esc(nameDraft)+'\" oninput=\"nameDraft=this.value\"><button class=\"wide\" onclick=\"join()\">Join the game</button><p class=\"muted center\">One phone per team</p></section>'}else if(play){out='<section class=\"center\"><h2>'+esc(s.me.name)+'</h2><p>You are registered. Waiting for the host to start.</p></section>'}else{out='<section class=\"center\"><h2>Join the game</h2><div class=\"qr-access\"><a href=\"/quiz/play\" aria-label=\"Open team registration\"><img class=\"qr\" src=\"/quiz/qr.svg\" alt=\"Scan to join\"></a><a class=\"admin-entry\" href=\"/quiz/host\" target=\"_blank\" rel=\"noopener\">Вход для администратора</a></div><p class=\"muted\">'+esc(s.joinUrl)+'</p><h3>'+s.teams.length+' teams ready</h3><div class=\"teams\">'+s.teams.map(t=>'<span class=\"tag\">'+esc(t.name)+(host?' <button style=\"padding:2px 8px\" onclick=\"cmd(\\'remove\\',\\''+t.id+'\\')\">×</button>':'')+'</span>').join('')+'</div></section>'}}\nelse if(s.phase==='finished'){out=ranking(s)}\nelse if(play&&!s.me){out='<section class=\"center\"><h2>The game has started</h2><p>Registration is closed. Please ask the host.</p></section>'}\nelse{out='<section><div class=\"line\"><small>QUESTION '+(s.round+1)+' / '+s.totalQuestions+(s.question.country?' · '+esc(s.question.country):'')+'</small><b class=\"timer\" id=\"timer\"></b></div><h2>'+esc(s.question.text)+'</h2><div class=\"options\">'+s.question.options.map((o,i)=>'<button class=\"option'+(host&&s.hostNote?.correct===i?' right':'')+(s.me?.choice===i?' chosen':'')+'\" '+(play&&s.phase==='active'&&s.me?.choice==null?'onclick=\"vote('+i+')\"':'disabled')+'>'+letters[i]+'. '+esc(o)+'</button>').join('')+'</div>';\nif(s.phase==='active')out+='<p class=\"muted\">'+(play?(s.me?.choice!=null?'Answer received. Waiting for the host.':'Choose one answer.'):(s.answered+' / '+s.teams.length+' teams answered'))+'</p>';\nelse out+='<p class=\"muted center\">Voting closed. Listen to the host.</p>';\nif(host&&s.hostNote){const n=s.hostNote;out+='<div class=\"host-note\"><small>ТОЛЬКО ДЛЯ ВЕДУЩЕГО</small><h3>'+letters[n.correct]+'. '+esc(s.question.options[n.correct])+'</h3><p class=\"note-en\">'+esc(n.en)+'</p><p class=\"note-ru\">'+esc(n.ru)+'</p></div>'}\nout+='</section>';if(s.phase==='reveal'&&host)out+=ranking(s)}\nif(host){out+='<section><h3>Host controls</h3><div class=\"line\"><button onclick=\"cmd(\\'start\\')\" '+(s.phase==='lobby'&&s.teams.length?'':'disabled')+'>Start quiz</button><button onclick=\"cmd(\\'close\\')\" '+(s.phase==='active'?'':'disabled')+'>Close voting</button><button onclick=\"cmd(\\'next\\')\" '+(s.phase==='reveal'?'':'disabled')+'>'+(s.round===s.totalQuestions-1?'Show final results':'Next question')+'</button></div><button onclick=\"cmd(\\'reset\\')\">Reset game</button> <a href=\"/quiz/screen\" target=\"_blank\" rel=\"noopener\">Open audience screen</a></section>'}\nel('view').innerHTML=out}\nfunction updateClock(){const t=el('timer');if(t)t.textContent=state?.phase==='active'?Math.ceil(Math.max(0,clockRemaining-(performance.now()-clockAt))/1000)+'s':''}\nlet polling=false;async function poll(){if(polling)return;polling=true;try{const requestedToken=team?.token;const s=await request('state',undefined,mode==='host'&&auth?{'X-Host-Key':hostKey}:teamHeaders());if(requestedToken!==team?.token)return;lastSuccess=Date.now();el('status').textContent='';if(team&&(!s.me||team.generation!==s.generation)){team=null;localStorage.removeItem('weddingTeam')}state=s;clockAt=performance.now();clockRemaining=s.remaining;const sig=JSON.stringify({...s,remaining:0});if(sig!==signature){signature=sig;if(!(mode==='play'&&s.phase==='lobby'&&!s.me&&el('name')))render(s)}updateClock()}catch(e){el('status').textContent='Connection lost — reconnecting…'}finally{polling=false}}\n(async()=>{if(mode==='host'&&hostKey){try{await request('auth',{}, {'X-Host-Key':hostKey});auth=true}catch(e){sessionStorage.removeItem('weddingHost')}}await poll();setInterval(poll,750);setInterval(updateClock,150)})();\n</script></html>"
QUIZ_HOST_NOTES=json.loads("[[\"Guests break porcelain for good luck, and the couple has to clean up the mess together.\",\"Гости бьют фарфор на счастье, а молодожёны вместе убирают осколки.\"],[\"The groom has to negotiate and pay to get his shoes back.\",\"Жених должен договориться о выкупе своих туфель.\"],[\"Guests buy pieces of the tie to give money to the newlyweds.\",\"Гости покупают кусочки галстука, чтобы подарить деньги молодожёнам.\"],[\"This tradition is called blackening. Friends cover the bride or groom with all kinds of messy things, such as eggs and flour.\",\"Традиция называется blackening. Друзья обливают или обсыпают жениха или невесту разными пачкающими продуктами, например яйцами и мукой.\"],[\"A whale's tooth, known as a tabua, is a highly valued ceremonial gift in Fijian culture, including marriage traditions.\",\"Зуб кита, называемый tabua, — ценный церемониальный дар на Фиджи, в том числе в свадебных традициях.\"],[\"Sharing one bowl and one spoon symbolizes sharing and working together in married life.\",\"Общая тарелка и ложка символизируют взаимопомощь и совместную жизнь.\"],[\"The wooden goose represents loyalty and commitment in marriage.\",\"Деревянный гусь символизирует верность и преданность в браке.\"],[\"Question number three was about Spain, where guests sometimes cut the groom's tie into pieces and sell them.\",\"Третий вопрос был об Испании, где гости иногда разрезают галстук жениха на кусочки и продают их.\"],[\"According to one version of the tradition, friends whose names disappear during the celebration may be the next to get married.\",\"По одной из версий традиции, подруги, чьи имена сотрутся во время праздника, могут следующими выйти замуж.\"],[\"The groom's friends take off his shoes and cut the ends of his socks.\",\"Друзья жениха снимают с него туфли и отрезают кончики носков.\"],[\"The same tradition applies when the groom leaves the room: male guests may kiss the bride.\",\"Когда жених выходит из зала, гости-мужчины тоже могут поцеловать невесту.\"]]")
quiz_lock=threading.RLock()
def quiz_new():
    return dict(generation=secrets.token_hex(12),phase='lobby',round=-1,deadline=0,started=0,teams={})
quiz=quiz_new()
def quiz_reveal():
    if quiz['phase']!='active':return
    correct=QUIZ_QUESTIONS[quiz['round']][3]
    for team in quiz['teams'].values():
        if team['choice']==correct:
            team['score']+=1
            team['total_ms']+=team['elapsed']
    quiz['phase']='reveal'
def quiz_tick():
    if quiz['phase']=='active' and (now()>=quiz['deadline'] or all(t['choice'] is not None for t in quiz['teams'].values())):
        quiz_reveal()
def quiz_team(token):
    if not token:return None
    return next((t for t in quiz['teams'].values() if secrets.compare_digest(t['token'],token)),None)
def quiz_start():
    quiz.update(phase='active',round=quiz['round']+1,started=now())
    quiz['deadline']=quiz['started']+20000
    for t in quiz['teams'].values():t.update(choice=None,elapsed=0)
def quiz_state(h):
    is_host=secrets.compare_digest(h.headers.get('X-Host-Key',''),key)
    show_scores=is_host or quiz['phase']=='finished'
    rows=list(quiz['teams'].values())
    if show_scores:rows.sort(key=lambda t:(-t['score'],t['total_ms'],t['name'].casefold()))
    d=dict(totalQuestions=len(QUIZ_QUESTIONS),generation=quiz['generation'],phase=quiz['phase'],round=quiz['round'],remaining=max(0,quiz['deadline']-now()) if quiz['phase']=='active' else 0,teams=[dict(id=t['id'],name=t['name'],**({'score':t['score']} if show_scores else {})) for t in rows],answered=sum(t['choice'] is not None for t in rows),joinUrl=h.base()+'/quiz/play')
    t=quiz_team(h.headers.get('X-Team-Token',''))
    d['me']=dict(name=t['name'],choice=t['choice'],**({'score':t['score']} if show_scores else {})) if t else None
    if quiz['round']>=0 and quiz['phase']!='finished':
        c,q,o,a,e=QUIZ_QUESTIONS[quiz['round']]
        d['question']=dict(country=c,text=q,options=o)
        if quiz['phase']=='reveal' and is_host:
            en,ru=QUIZ_HOST_NOTES[quiz['round']]
            d['hostNote']=dict(correct=a,en=en,ru=ru)
    return d
def quiz_get(h,p):
    if p in ('/quiz','/quiz/','/quiz/play','/quiz/host','/quiz/screen'):return h.send(QUIZ_HTML,'text/html; charset=utf-8')
    if p=='/quiz/qr.svg':
        f=io.BytesIO();qrcode.make(h.base()+'/quiz/play',image_factory=SvgPathImage).save(f);return h.send(f.getvalue(),'image/svg+xml')
    if p=='/quiz/api/state':
        with quiz_lock:
            quiz_tick();return h.send(quiz_state(h))
    return h.send({'error':'Not found'},status=404)
def quiz_post(h,p):
    try:
        n=int(h.headers.get('Content-Length',0));require(0<n<=8192,'Invalid request');d=json.loads(h.rfile.read(n));require(isinstance(d,dict),'Invalid request')
        with quiz_lock:
            quiz_tick()
            if p in ('/quiz/api/auth','/quiz/api/host'):
                if not secrets.compare_digest(h.headers.get('X-Host-Key',''),key):return h.send({'error':'Invalid host key'},status=403)
                if p.endswith('/auth'):return h.send({'ok':True})
                c=d.get('command')
                if c=='start':
                    require(quiz['phase']=='lobby' and bool(quiz['teams']),'Register teams first');quiz_start()
                elif c=='next':
                    require(quiz['phase']=='reveal','Reveal the answer first')
                    if quiz['round']==len(QUIZ_QUESTIONS)-1:quiz['phase']='finished'
                    else:quiz_start()
                elif c=='close':
                    require(quiz['phase']=='active','Question already closed');quiz_reveal()
                elif c=='reset':
                    quiz.clear();quiz.update(quiz_new())
                elif c=='remove':
                    require(quiz['phase']=='lobby','Only available in lobby');quiz['teams'].pop(d.get('value'),None)
                else:raise ValueError('Unknown command')
                return h.send({'ok':True})
            if p=='/quiz/api/join':
                name=str(d.get('name','')).strip()
                require(quiz['phase']=='lobby','Registration is closed');require(1<=len(name)<=40,'Enter a team name (1–40 characters)');require(len(quiz['teams'])<40,'Lobby is full');require(not any(t['name'].casefold()==name.casefold() for t in quiz['teams'].values()),'This name is already taken')
                i=secrets.token_hex(8);t=secrets.token_urlsafe(24)
                quiz['teams'][i]=dict(id=i,token=t,name=name,score=0,total_ms=0,choice=None,elapsed=0)
                return h.send(dict(id=i,token=t,generation=quiz['generation']))
            if p=='/quiz/api/answer':
                t=quiz_team(h.headers.get('X-Team-Token',''));require(t is not None and d.get('generation')==quiz['generation'],'Please join again');require(d.get('round')==quiz['round'],'Question changed')
                if t['choice'] is not None:return h.send({'ok':True})
                require(quiz['phase']=='active' and now()<quiz['deadline'],'Time is up')
                c=d.get('choice');require(type(c) is int and 0<=c<4,'Invalid answer')
                t.update(choice=c,elapsed=round(now()-quiz['started']));quiz_tick();return h.send({'ok':True})
            return h.send({'error':'Not found'},status=404)
    except (ValueError,TypeError,KeyError,OverflowError) as e:return h.send({'error':str(e)},status=400)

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
        if p=='/quiz' or p.startswith('/quiz/'):return quiz_get(self,p)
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
        if p.startswith('/quiz/'):return quiz_post(self,p)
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
