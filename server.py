import os, json, time, secrets, random, threading, hmac, math, gzip
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
ADMIN=os.environ.get('PINBALL_ADMIN') or secrets.token_urlsafe(24)
if 'PINBALL_ADMIN' not in os.environ: print('Local host password:',ADMIN,flush=True)
HTML=Path(__file__).with_name('index.html').read_bytes(); lock=threading.RLock(); rng=random.SystemRandom()
players={}; pin=secrets.token_urlsafe(9); phase='lobby'; start=0; paths=[]; prizes=3; race=0; track_data=b""; track_zip=b""
now=time.monotonic

FPS=120
SLOW=2.35
DT=1/120
# Shared irregular obstacle course with angled rails and moving bumpers.
PEGS=[(35, 79, 8), (111, 104, 12), (183, 72, 7), (249, 119, 15), (324, 82, 9), (386, 116, 10), (67, 164, 13), (156, 185, 9), (289, 166, 12), (376, 192, 8), (35, 224, 8), (117, 246, 12), (311, 239, 8), (386, 264, 12), (74, 294, 10), (204, 285, 16), (270, 318, 9), (347, 308, 12), (34, 360, 9), (126, 354, 12), (225, 369, 8), (312, 380, 14), (388, 348, 8), (59, 410, 13), (170, 434, 10), (277, 419, 9), (369, 449, 12), (33, 482, 8), (111, 497, 11), (204, 481, 15), (300, 492, 10), (390, 510, 9), (65, 549, 10), (169, 554, 8), (253, 548, 13), (337, 556, 8)]
RAILS=[(17, 124, 81, 141, 6), (274, 139, 347, 155, 6), (145, 216, 201, 197, 6), (222, 260, 278, 279, 6), (18, 315, 87, 336, 7), (316, 329, 400, 307, 6), (81, 390, 138, 410, 6), (225, 451, 291, 469, 7), (22, 520, 80, 535, 6), (308, 524, 365, 541, 6)]
MOVING=[(210, 92, 1.82, 0, 143, 15), (207, 105, 1.68, 1.1, 333, 18), (210, 106, 1.45, 2, 518, 17)]
def bumpers(t):
 return [(c+a*math.sin(t*w+ph),y,r,a*w*math.cos(t*w+ph)) for c,a,w,ph,y,r in MOVING]
def rail_contacts(x,y):
 for ax,ay,bx,by,r in RAILS:
  if y<min(ay,by)-r-8 or y>max(ay,by)+r+8:continue
  dx=bx-ax;dy=by-ay;u=max(0,min(1,((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy)))
  yield (ax+dx*u,ay+dy*u,r,0)
def simulate():
 x=rng.uniform(20,400); y=34.; vx=rng.uniform(-55,55); vy=rng.uniform(5,45); pts=[(0,x,y)]; high=y; stall=0
 for step in range(1,120*36+1):
  t=step*DT; vx+=rng.uniform(-40,40)*DT;vy=min(160,vy+330*DT);vx*=.999;x+=vx*DT;y+=vy*DT
  if x<10:x=10;vx=abs(vx)*.8
  if x>410:x=410;vx=-abs(vx)*.8
  obs=[(a,b,r,0) for a,b,r in PEGS if abs(y-b)<34]+list(rail_contacts(x,y))+bumpers(t)
  for a,b,r,ov in obs:
   dx=x-a;dy=y-b;d2=dx*dx+dy*dy;rad=r+7
   if d2>=rad*rad:continue
   d=max(.001,math.sqrt(d2));nx=dx/d;ny=dy/d
   if d<.01:nx=1;ny=0
   x=a+nx*(rad+.25);y=b+ny*(rad+.25);vn=(vx-ov)*nx+vy*ny
   if vn<0:
    k=1.48 if ov==0 else 1.65;vx-=k*vn*nx;vy-=k*vn*ny
    vx+=rng.uniform(-18,18)
  vx=max(-245,min(245,vx));vy=max(-155,min(170,vy))
  if y>high+3:high=y;stall=0
  else:stall+=DT
  if stall>.45:vx+=rng.choice([-1,1])*120;vy-=25;stall=0
  if y<22:y=22;vy=abs(vy)*.5
  pts.append((t,x,min(y,590)))
  if y>=590:return pts
 # Rare stuck-ball recovery: keep same trajectory and release downwards.
 while y<590:
  t+=1/FPS;y=min(590,y+3);x=max(10,min(410,x+vx/FPS*.25));pts.append((t,x,y))
 return pts

def begin():
 global phase,start,paths,race,track_data,track_zip
 paths=[];race+=1
 ids=list(players);rng.shuffle(ids)
 for token in ids:
  pts=simulate();paths.append((token,pts[-1][0]*SLOW,pts,rng.randrange(360)))
 paths.sort(key=lambda p:p[1]);track_data=json.dumps(dict(race=race,fps=FPS/SLOW,slow=SLOW,tracks=[dict(name=players[k]['name'],hue=hue,duration=d,points=[[round(x,1),round(y,1)] for _,x,y in pts]) for k,d,pts,hue in paths]),ensure_ascii=False,separators=(',',':')).encode();track_zip=gzip.compress(track_data,compresslevel=3);start=now()+3;phase='running'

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
   e=max(0,min(elapsed,d));j=min(len(pts)-1,int(e*FPS/SLOW));_,x,y=pts[j]
   balls.append(dict(name=players[k]['name'],x=round(x,1),y=round(y,1),hue=hue,done=elapsed>=d,own=k==t))
   if elapsed>=d:rank.append(dict(name=players[k]['name'],time=round(d,2)))
  s.update(balls=balls,rank=rank)
 return s
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def send(self,b,typ,status=200,compressed=False):
  self.send_response(status);self.send_header('Content-Type',typ);
  if compressed:self.send_header('Content-Encoding','gzip')
  self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.send_header('X-Robots-Tag','noindex, nofollow');self.send_header('Referrer-Policy','no-referrer');self.end_headers();self.wfile.write(b)
 def js(self,d,status=200):self.send(json.dumps(d,ensure_ascii=False).encode(),'application/json; charset=utf-8',status)
 def token(self):return self.headers.get('X-Game-Token','')
 def do_GET(self):
  try:
   p=urlparse(self.path).path
   if p=='/api/state':
    with lock:self.js(state(self.token()))
   elif p=='/api/tracks':
    with lock:
     t=self.token()
     if not(hmac.compare_digest(t,ADMIN) or t in players):self.js({'error':'참가 필요'},403);return
     compressed='gzip' in self.headers.get('Accept-Encoding','');self.send(track_zip if compressed else track_data,'application/json; charset=utf-8',compressed=compressed)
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
