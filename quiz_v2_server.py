import os,json,time,secrets,hmac,threading,random
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlparse
ADMIN=os.environ.get('QUIZ_ADMIN') or secrets.token_urlsafe(24)
if not os.environ.get('QUIZ_ADMIN'):print('Local host password:',ADMIN,flush=True)
HTML=Path(__file__).with_name('quiz_v2.html').read_bytes()
LOCK=threading.RLock(); clock=time.monotonic

def validate(raw):
 if not isinstance(raw,list) or not 1<=len(raw)<=100:raise ValueError('문제는 1~100개까지 등록할 수 있습니다.')
 out=[]
 for q in raw:
  title=str(q['question']).strip();opts=[str(x).strip() for x in q['options']];ans=int(q['answer']);seconds=int(q.get('seconds',10));mult=int(q.get('multiplier',1))
  if not title or len(title)>250 or len(opts)!=4 or any(not x or len(x)>120 for x in opts) or len(set(opts))!=4 or ans not in range(4) or not 5<=seconds<=60 or mult not in (1,2):raise ValueError('문제, 서로 다른 보기 4개, 정답, 제한시간 및 배점을 확인하세요.')
  out.append(dict(question=title,options=opts,answer=ans,seconds=seconds,multiplier=mult))
 return out
Q=validate(json.loads(os.environ['QUIZ_QUESTIONS_JSON'])) if os.environ.get('QUIZ_QUESTIONS_JSON') else []
P={}; pin=secrets.token_urlsafe(9); phase='lobby'; idx=-1; begins=ends=0; rev=0; previous={}; awards={}; podium=0; last_id=0

def ranking():
 return sorted(P.items(),key=lambda p:(-p[1]['score'],-p[1]['correct'],p[1]['response'],p[1]['order']))
def ranks():
 return [dict(name=p['name'],score=p['score'],correct=p['correct'],streak=p['streak'],rank=i+1,delta=previous.get(k,i+1)-(i+1),gain=awards.get(k,0)) for i,(k,p) in enumerate(ranking())]
def change(p):
 global phase,rev
 phase=p;rev+=1

def launch():
 global idx,begins,ends,previous,awards
 idx+=1;previous={k:i+1 for i,(k,_) in enumerate(ranking())};awards={}
 for p in P.values():p['choice']=None;p['time']=None
 begins=clock()+3;ends=begins+Q[idx]['seconds'];change('countdown')
def reveal():
 q=Q[idx]
 for k,p in P.items():
  correct=p['choice']==q['answer'];p['streak']=p['streak']+1 if correct else 0
  gain=0
  if correct:
   speed=round(500*(1-min(1,p['time']/q['seconds'])));bonus=min(300,max(0,p['streak']-1)*100);gain=(500+speed+bonus)*q['multiplier'];p['correct']+=1;p['response']+=p['time']
  p['score']+=gain;awards[k]=gain
 change('reveal')
def tick():
 if phase=='countdown' and clock()>=begins:change('question')
 if phase=='question' and clock()>=ends:reveal()
def state(t):
 tick();host=hmac.compare_digest(t,ADMIN);me=P.get(t)
 if me:me['seen']=clock()
 s=dict(host=host,joined=me is not None,phase=phase,rev=rev,count=len(P))
 if not(host or me):return s
 s.update(number=idx+1,total=len(Q))
 if host:s.update(pin=pin,online=sum(clock()-p['seen']<15 for p in P.values()),players=[dict(name=p['name'],online=clock()-p['seen']<15,answered=p['choice'] is not None) for p in P.values()])
 if host and phase=='lobby':s['questions']=Q
 if me:s.update(me=me['name'],score=me['score'],choice=me['choice'],streak=me['streak'])
 if phase in ('countdown','question','reveal','leaderboard'):
  q=Q[idx];s.update(question={k:v for k,v in q.items() if k!='answer'},remaining=max(0,(begins if phase=='countdown' else ends)-clock()),answered=sum(p['choice'] is not None for p in P.values()))
  if phase in ('reveal','leaderboard'):
   s.update(answer=q['answer'],counts=[sum(p['choice']==i for p in P.values()) for i in range(4)])
   if me:s.update(gain=awards.get(t,0),wasCorrect=me['choice']==q['answer'])
 if phase in ('leaderboard','podium','finished'):
  rr=ranks()
  if phase=='podium':s.update(podium=podium,winners=rr[max(0,min(3,len(rr))-podium):min(3,len(rr))])
  else:
   s['ranks']=rr if host or phase=='finished' else rr[:10]
   if me:s['myRank']=next((i+1 for i,(k,_) in enumerate(ranking()) if k==t),None)
 return s
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def send(self,body,typ,status=200):
  self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Robots-Tag','noindex, nofollow');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
 def js(self,d,status=200):self.send(json.dumps(d,ensure_ascii=False,separators=(',',':')).encode(),'application/json; charset=utf-8',status)
 def token(self):return self.headers.get('X-Quiz-Token','')
 def do_GET(self):
  try:
   p=urlparse(self.path).path
   if p=='/api/state':
    with LOCK:self.js(state(self.token()))
   elif p in ('/','/host'):self.send(HTML,'text/html; charset=utf-8')
   elif p=='/health':self.js({'ok':True})
   else:self.js({'error':'Not found'},404)
  except (BrokenPipeError,ConnectionResetError):pass
 def do_POST(self):
  global Q,pin,idx,podium,last_id,previous,awards
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=250000:raise ValueError('요청 크기 오류')
   d=json.loads(self.rfile.read(n));t=self.token();p=urlparse(self.path).path
   with LOCK:
    tick();host=hmac.compare_digest(t,ADMIN);me=P.get(t)
    if p=='/api/join':
     if phase!='lobby':raise ValueError('이미 시작했습니다.')
     if not hmac.compare_digest(str(d.get('pin','')),pin):raise ValueError('참가 링크를 확인하세요.')
     name=str(d.get('name','')).strip()
     if not 1<=len(name)<=20 or any(x['name'].casefold()==name.casefold() for x in P.values()):raise ValueError('중복되지 않는 1~20자 닉네임을 입력하세요.')
     if len(P)>=100:raise ValueError('최대 100명까지 참가 가능합니다.')
     last_id+=1;t=secrets.token_urlsafe(24);P[t]=dict(name=name,seen=clock(),score=0,correct=0,streak=0,response=0,choice=None,time=None,order=last_id);self.js({'token':t});return
    if p=='/api/answer':
     if not me or phase!='question' or d.get('number')!=idx+1 or me['choice'] is not None:raise ValueError('응답이 마감되었거나 이미 제출했습니다.')
     c=d.get('choice')
     if type(c)!=int or c not in range(4):raise ValueError('보기 오류')
     me['choice']=c;me['time']=max(0,clock()-begins);self.js(state(t));return
    if not host:self.js({'error':'사회자 인증 필요'},403);return
    if p=='/api/save' and phase=='lobby':Q=validate(d['questions']);change('lobby')
    elif p=='/api/shuffle' and phase=='lobby':random.SystemRandom().shuffle(Q);change('lobby')
    elif p=='/api/kick' and phase=='lobby':
     k=next((k for k,v in P.items() if v['name']==d.get('name')),None)
     if k:del P[k];change('lobby')
    elif p=='/api/start' and phase=='lobby':
     if not P or not Q:raise ValueError('참가자와 문제를 등록하세요.')
     idx=-1;launch()
    elif p=='/api/reveal' and phase=='question':reveal()
    elif p=='/api/leaderboard' and phase=='reveal':change('leaderboard')
    elif p=='/api/next' and phase=='leaderboard':
     if idx+1<len(Q):launch()
     else:podium=1;change('podium')
    elif p=='/api/podium' and phase=='podium':
     if podium<min(3,len(P)):podium+=1;change('podium')
     else:change('finished')
    elif p=='/api/reset':
     idx=-1;podium=0;previous={};awards={};P.clear();pin=secrets.token_urlsafe(9);change('lobby')
    else:raise ValueError('현재 진행 단계에서는 실행할 수 없습니다.')
    self.js(state(t))
  except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as e:
   try:self.js({'error':str(e)},400)
   except (BrokenPipeError,ConnectionResetError):pass
  except (BrokenPipeError,ConnectionResetError):pass
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','10000'))),Handler).serve_forever()
