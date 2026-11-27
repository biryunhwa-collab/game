import os, json, time, secrets, random, threading, hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
ADMIN=os.environ.get('PINBALL_ADMIN') or secrets.token_urlsafe(24)
if 'PINBALL_ADMIN' not in os.environ: print('Local host password:',ADMIN,flush=True)
HTML=Path(__file__).with_name('index.html').read_bytes(); lock=threading.RLock(); rng=random.SystemRandom()
players={}; pin=secrets.token_urlsafe(9); phase='lobby'; start=0; paths=[]; prizes=3; race=0
now=time.monotonic

def begin():
 global phase,start,paths,race
 ids=list(players);rng.shuffle(ids);paths=[];race+=1
 for rank,t in enumerate(ids):
  duration=17+9*rank/max(1,len(ids)-1); x=rng.uniform(25,395);pts=[(0,x,35)]
  for j in range(12):
   y=79+j*40; cols=[30+45*k+22*(j%2) for k in range(9) if 20<30+45*k+22*(j%2)<400];peg=min(cols,key=lambda a:abs(a-x));direction=rng.choice([-1,1]);x=max(15,min(405,peg+direction*17));at=duration*(j+1)/13.8;pts.append((at,x,y-8));x=max(15,min(405,x+direction*rng.uniform(7,36)));pts.append((at+duration*.022,x,y+9))
  pts.append((duration,max(18,min(402,x+rng.uniform(-25,25))),590));paths.append((t,duration,pts,rng.randrange(360)))
 start=now()+3;phase='running'

def state(t):
 global phase
 host=hmac.compare_digest(t,ADMIN);me=players.get(t)
 if me:me['seen']=now()
 elapsed=now()-start
 if phase=='running' and elapsed>=max((d for _,d,_,_ in paths),default=0)+.5:phase='finished'
 s=dict(host=host,joined=me is not None,phase=phase,count=len(players),race=race)
 if not(host or me):return s
 s['prizes']=prizes
 if host:s.update(pin=pin,online=sum(now()-p['seen']<15 for p in players.values()),lobby=[dict(name=p['name'],online=now()-p['seen']<15) for p in players.values()])
 if me:s['me']=me['name']
 if phase in ('running','finished'):
  s['elapsed']=round(elapsed,3);balls=[];rank=[]
  for k,d,pts,hue in paths:
   e=max(0,min(elapsed,d));a,b=pts[0],pts[-1]
   for j in range(1,len(pts)):
    if e<=pts[j][0]:a,b=pts[j-1],pts[j];break
   f=max(0,min(1,(e-a[0])/max(.001,b[0]-a[0])));x=a[1]+(b[1]-a[1])*f;y=a[2]+(b[2]-a[2])*f
   balls.append(dict(name=players[k]['name'],x=round(x,1),y=round(y,1),hue=hue,done=elapsed>=d,own=k==t))
   if elapsed>=d:rank.append(dict(name=players[k]['name'],time=round(d,2)))
  s.update(balls=balls,rank=rank)
 return s
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def send(self,b,typ,status=200):
  self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.send_header('X-Robots-Tag','noindex, nofollow');self.send_header('Referrer-Policy','no-referrer');self.end_headers();self.wfile.write(b)
 def js(self,d,status=200):self.send(json.dumps(d,ensure_ascii=False).encode(),'application/json; charset=utf-8',status)
 def token(self):return self.headers.get('X-Game-Token','')
 def do_GET(self):
  try:
   p=urlparse(self.path).path
   if p=='/api/state':
    with lock:self.js(state(self.token()))
   elif p in ('/','/host'):self.send(HTML,'text/html; charset=utf-8')
   elif p=='/health':self.js({'ok':True})
   elif p=='/robots.txt':self.send(b'User-agent: *\nDisallow: /\n','text/plain')
   else:self.js({'error':'Not found'},404)
  except (BrokenPipeError,ConnectionResetError):pass
 def do_POST(self):
  global phase,pin,prizes,paths
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=4096:raise ValueError('잘못된 요청')
   d=json.loads(self.rfile.read(n));t=self.token();p=urlparse(self.path).path
   with lock:
    state(t)
    if p=='/api/join':
     if phase!='lobby':raise ValueError('이미 시작했어요.')
     if not hmac.compare_digest(str(d.get('pin','')),pin):raise ValueError('참가 코드를 확인하세요.')
     name=str(d.get('name','')).strip()
     if not 1<=len(name)<=20 or any(v['name'].casefold()==name.casefold() for v in players.values()):raise ValueError('중복되지 않는 1~20자 닉네임을 입력하세요.')
     if len(players)>=100:raise ValueError('최대 100명입니다.')
     t=secrets.token_urlsafe(24);players[t]=dict(name=name,seen=now());self.js({'token':t});return
    if not hmac.compare_digest(t,ADMIN):self.js({'error':'사회자 인증 필요'},403);return
    if p=='/api/start' and phase=='lobby':
     if not players or any(now()-v['seen']>=15 for v in players.values()):raise ValueError('참가자 접속을 확인하세요.')
     count=d.get('prizes',3)
     if type(count)!=int or not 1<=count<=10:raise ValueError('당첨 인원은 1~10명입니다.')
     prizes=min(count,len(players));begin()
    elif p=='/api/kick' and phase=='lobby':
     k=next((k for k,v in players.items() if v['name']==d.get('name')),None)
     if k:del players[k]
    elif p=='/api/replay' and phase=='finished':phase='lobby';paths=[]
    elif p=='/api/reset':phase='lobby';paths=[];players.clear();pin=secrets.token_urlsafe(9)
    else:raise ValueError('지금 실행할 수 없습니다.')
    self.js(state(t))
  except (ValueError,TypeError,KeyError,AttributeError) as e:
   try:self.js({'error':str(e)},400)
   except (BrokenPipeError,ConnectionResetError):pass
  except (BrokenPipeError,ConnectionResetError):pass
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','10000'))),Handler).serve_forever()
