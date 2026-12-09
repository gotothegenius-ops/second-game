import json, os, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path
os.environ['HOST_KEY']='smoke-test-only'
os.environ['PORT']='18765'
os.environ['PUBLIC_URL']='http://127.0.0.1:18765'
p=subprocess.Popen([sys.executable,'server.py'],env=os.environ.copy())
base='http://127.0.0.1:18765'
def req(path,data=None,headers=None):
    h=dict(headers or {})
    if data is not None:h['Content-Type']='application/json'
    q=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers=h)
    with urllib.request.urlopen(q,timeout=3) as r:
        raw=r.read()
        return json.loads(raw) if r.headers.get_content_type()=='application/json' else raw
try:
    for _ in range(30):
        try:
            assert req('/health')['ok']
            break
        except OSError:time.sleep(.2)
    else:raise AssertionError('Server failed to start')
    assert b'Wedding Quiz' in req('/')
    assert b'Wedding Quiz' in req('/quiz/play')
    assert b'<svg' in req('/quiz/qr.svg')
    assert req('/api/state')['phase']=='lobby'
    a=req('/quiz/api/join',{'name':'Team A'})
    b=req('/quiz/api/join',{'name':'Team B'})
    host={'X-Host-Key':'smoke-test-only'}
    def action(c):return req('/quiz/api/host',{'command':c},host)
    try:action('invalid')
    except urllib.error.HTTPError as e:assert e.code==400
    else:raise AssertionError('Invalid command accepted')
    action('start')
    answers=[1,3,0,2,1,3,0,1,2,3,0]
    for i,correct in enumerate(answers):
        s=req('/quiz/api/state')
        assert s['round']==i and s['phase']=='active' and s['totalQuestions']==11
        assert ' / ' in s['question']['text'] and all(' / ' in o for o in s['question']['options'])
        if i==7:assert s['question']['text']=='What was question number three about? / О чём был третий вопрос?' and s['question']['country']==''
        assert 'correct' not in s['question'] and 'hostNote' not in s
        assert all('score' not in t for t in s['teams'])
        assert 'hostNote' not in req('/quiz/api/state',headers=host)
        for t,choice in [(a,correct),(b,(correct+1)%4)]:
            req('/quiz/api/answer',{'choice':choice,'round':i,'generation':t['generation']},{'X-Team-Token':t['token']})
        s=req('/quiz/api/state')
        assert s['phase']=='reveal' and 'correct' not in s['question'] and 'explanation' not in s['question'] and 'hostNote' not in s
        assert all('score' not in t for t in s['teams'])
        player=req('/quiz/api/state',headers={'X-Team-Token':a['token']})
        assert 'score' not in player['me'] and 'hostNote' not in player
        private=req('/quiz/api/state',headers=host)
        assert private['hostNote']['correct']==correct and private['hostNote']['en'] and private['hostNote']['ru']
        assert private['teams'][0]['score']==i+1 and private['teams'][1]['score']==0
        action('next')
    final=req('/quiz/api/state')
    assert final['phase']=='finished' and [t['score'] for t in final['teams']]==[11,0]
    action('reset')
    assert not req('/quiz/api/state')['teams']
    assert req('/api/state')['phase']=='lobby'
    print('All wedding quiz smoke tests passed')
finally:
    p.terminate()
    p.wait(timeout=5)
