import os, json, sqlite3, secrets, hmac, asyncio
from pathlib import Path
from datetime import datetime, timedelta, timezone, date
from zoneinfo import ZoneInfo
from contextlib import asynccontextmanager, contextmanager
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import Literal

ROOT=Path(__file__).parent
DB=Path(os.getenv('DEMENCARE_DB',str(ROOT/'demencare.sqlite3')))
CAREGIVER_KEY=os.getenv('DEMENCARE_CAREGIVER_KEY','demo-caregiver')
if os.getenv('DEMENCARE_CLOUD')=='1' and (len(CAREGIVER_KEY)<24 or CAREGIVER_KEY=='demo-caregiver'):
    raise RuntimeError('A private cloud demo key is required')
TZ=ZoneInfo('Asia/Kuala_Lumpur')
UTC=timezone.utc

def now(): return datetime.now(UTC)
def stamp(dt=None): return (dt or now()).isoformat()
@contextmanager
def db():
    c=sqlite3.connect(DB,timeout=10); c.row_factory=sqlite3.Row
    try:
        with c: yield c
    finally: c.close()

def init():
    with db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS reminders(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, reminder_id TEXT, scheduled_at TEXT, triggered_at TEXT, status TEXT, responded_at TEXT, snoozed_until TEXT, title TEXT, category TEXT, prompt TEXT, mode TEXT);
        CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT);
        CREATE TABLE IF NOT EXISTS facts(id TEXT PRIMARY KEY, payload TEXT);
        ''')
        if not c.execute("SELECT 1 FROM meta WHERE key='initialized'").fetchone():
            for i,(title,cat,t) in enumerate([('Morning medication','Medication','08:00'),('Breakfast','Meal','08:30'),('Lunch','Meal','12:30'),('Evening medication','Medication','20:00')]):
                p=dict(id=f'r{i+1}',title=title,category=cat,time=t,repeat='Every day',mode='Visual + spoken',prompt='',enabled=True,once_date=None,updated_at=stamp(),created_by='demo-caregiver',timezone='Asia/Kuala_Lumpur',medication_verified=cat=='Medication')
                c.execute('INSERT INTO reminders VALUES(?,?)',(p['id'],json.dumps(p)))
            local=now().astimezone(TZ); expiry=(local+timedelta(days=1)).replace(hour=0,minute=0,second=0,microsecond=0)
            f=dict(id='f1',topic='daughter visit',value='Your daughter Sarah plans to visit at 6 PM today.',source='Fictional caregiver',updated_at=stamp(),valid_until=expiry.isoformat(),approved=True)
            c.execute('INSERT INTO facts VALUES(?,?)',(f['id'],json.dumps(f)))
            c.execute("INSERT INTO meta VALUES('initialized','yes')")

def getmeta(c,k):
    r=c.execute('SELECT value FROM meta WHERE key=?',(k,)).fetchone(); return r[0] if r else None

def setmeta(c,k,v): c.execute('INSERT INTO meta VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(k,v))
def rows(c): return [json.loads(r[0]) for r in c.execute('SELECT payload FROM reminders')]
def caregiver(authorization:str=Header(default='')):
    if not hmac.compare_digest(authorization,'Bearer '+CAREGIVER_KEY): raise HTTPException(401,'Caregiver key required')
def device(authorization:str=Header(default='')):
    with db() as c: token=getmeta(c,'device_token')
    if not token or not hmac.compare_digest(authorization,'Bearer '+token): raise HTTPException(401,'Pair device first')

def schedule_tick(at=None):
    at=at or now(); local=at.astimezone(TZ)
    with db() as c:
        for r in rows(c):
            if not r['enabled']: continue
            repeat=r['repeat']; wd=local.weekday()
            if (repeat=='Weekdays' and wd>=5) or (repeat=='Weekends' and wd<5) or (repeat=='Once' and r.get('once_date')!=local.date().isoformat()): continue
            hh,mm=map(int,r['time'].split(':')); due=local.replace(hour=hh,minute=mm,second=0,microsecond=0).astimezone(UTC)
            # Only trigger recent due occurrences; never replay old medication reminders.
            if not timedelta(0)<=at-due<timedelta(minutes=2): continue
            if datetime.fromisoformat(r['updated_at'])>due and at-due>timedelta(seconds=60): continue
            eid=r['id']+'@'+stamp(due)
            prompt=r['prompt'] or (('It is time for your scheduled medication reminder.' if r['category']=='Medication' else 'Reminder: '+r['title']))
            c.execute('INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?,?,?,?,?,?)',(eid,r['id'],stamp(due),None,'due',None,None,r['title'],r['category'],prompt,r['mode']))
        c.execute("UPDATE events SET status='due',triggered_at=NULL WHERE status='postponed' AND snoozed_until<=?",(stamp(at),))
        c.execute("UPDATE events SET status='no_response' WHERE status='displayed' AND triggered_at<=?",(stamp(at-timedelta(minutes=5)),))
        c.execute("UPDATE events SET status='not_delivered' WHERE status='due' AND COALESCE(snoozed_until,scheduled_at)<=? AND triggered_at IS NULL",(stamp(at-timedelta(minutes=15)),))
async def loop():
    while True:
        schedule_tick(); await asyncio.sleep(2)
@asynccontextmanager
async def lifespan(app):
    init(); task=asyncio.create_task(loop())
    try: yield
    finally: task.cancel()
app=FastAPI(title='DemenCare local prototype',lifespan=lifespan)
@app.get('/')
def home(): return FileResponse(ROOT/'web/index.html')
@app.get('/device')
def ui(): return FileResponse(ROOT/'web/device.html')
class Reminder(BaseModel):
    title:str=Field(min_length=1,max_length=60)
    category:Literal['Medication','Meal','Daily routine','Appointment','Other']
    time:str=Field(pattern=r'^([01]\d|2[0-3]):[0-5]\d$')
    repeat:Literal['Every day','Weekdays','Weekends','Once']
    mode:Literal['Visual + spoken','Visual only','Sound + visual','Spoken only']
    prompt:str=Field(default='',max_length=140)
    enabled:bool=True
    once_date:date|None=None
    medication_verified:bool=False
class Pair(BaseModel): code:str
class Response(BaseModel): status:Literal['displayed','acknowledged','postponed']
@app.get('/api/overview',dependencies=[Depends(caregiver)])
def overview():
    with db() as c:
        last=getmeta(c,'last_seen'); online=bool(last and now()-datetime.fromisoformat(last)<timedelta(seconds=15))
        events=[dict(r) for r in c.execute('SELECT * FROM events ORDER BY scheduled_at DESC LIMIT 100')]
        return dict(reminders=rows(c),events=events,online=online,last_seen=last,paired=bool(getmeta(c,'device_token')))
def save_reminder(p:Reminder,id=None):
    if p.repeat=='Once' and not p.once_date: raise HTTPException(422,'Choose a date for a one-time reminder')
    if p.category=='Medication' and not p.medication_verified: raise HTTPException(422,'Confirm existing caregiver-approved schedule')
    # Medication content fixed to a neutral reminder; never generate dose instructions.
    v=p.model_dump(mode='json'); v['id']=id or secrets.token_hex(8); v.update(updated_at=stamp(),created_by='demo-caregiver',timezone='Asia/Kuala_Lumpur')
    if p.category=='Medication': v['prompt']='It is time for your scheduled medication reminder.'
    with db() as c:
        if id and not c.execute('SELECT 1 FROM reminders WHERE id=?',(id,)).fetchone(): raise HTTPException(404,'Not found')
        c.execute('INSERT INTO reminders VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload',(v['id'],json.dumps(v)))
        if id: c.execute("UPDATE events SET status='cancelled' WHERE reminder_id=? AND status IN ('due','displayed','postponed')",(id,))
    return v
@app.post('/api/reminders',dependencies=[Depends(caregiver)])
def create(p:Reminder): return save_reminder(p)
@app.put('/api/reminders/{id}',dependencies=[Depends(caregiver)])
def update(id:str,p:Reminder): return save_reminder(p,id)
@app.delete('/api/reminders/{id}',dependencies=[Depends(caregiver)])
def delete(id:str):
    with db() as c:
        c.execute('DELETE FROM reminders WHERE id=?',(id,)); c.execute("UPDATE events SET status='cancelled' WHERE reminder_id=? AND status IN ('due','displayed','postponed')",(id,))
    return {'ok':True}
@app.post('/api/pairing-code',dependencies=[Depends(caregiver)])
def code():
    code=secrets.token_hex(8)
    with db() as c: setmeta(c,'pair_code',code);setmeta(c,'pair_expiry',stamp(now()+timedelta(minutes=5)))
    return {'code':code}
@app.post('/api/pair')
def pair(p:Pair):
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        code=getmeta(c,'pair_code'); exp=getmeta(c,'pair_expiry')
        if not code or not exp or now()>datetime.fromisoformat(exp) or not hmac.compare_digest(code,p.code): raise HTTPException(403,'Invalid or expired code')
        token=secrets.token_urlsafe(32);setmeta(c,'device_token',token);setmeta(c,'pair_code','');setmeta(c,'last_seen',stamp())
    return {'token':token}
@app.get('/api/device/state',dependencies=[Depends(device)])
def state():
    with db() as c:
        setmeta(c,'last_seen',stamp()); events=[dict(r) for r in c.execute("SELECT * FROM events WHERE status IN ('due','displayed') ORDER BY scheduled_at")]
    return {'events':events,'time':now().astimezone(TZ).isoformat(),'simulation':True}
@app.post('/api/device/events/{id}',dependencies=[Depends(device)])
def respond(id:str,p:Response):
    with db() as c:
        r=c.execute('SELECT * FROM events WHERE id=?',(id,)).fetchone()
        if not r or r['status'] not in ('due','displayed'): raise HTTPException(409,'Event no longer active')
        if p.status=='displayed': c.execute("UPDATE events SET status='displayed',triggered_at=COALESCE(triggered_at,?) WHERE id=?",(stamp(),id))
        elif p.status=='postponed': c.execute("UPDATE events SET status='postponed',responded_at=?,snoozed_until=? WHERE id=?",(stamp(),stamp(now()+timedelta(minutes=5)),id))
        else: c.execute("UPDATE events SET status='acknowledged',responded_at=? WHERE id=?",(stamp(),id))
    return {'ok':True}
def lookup(topic,at=None):
    at=at or now()
    with db() as c: facts=[json.loads(r[0]) for r in c.execute('SELECT payload FROM facts')]
    found=[f for f in facts if f['approved'] and f['topic'].casefold()==topic.casefold().strip()]
    if not found: return {'status':'unavailable','answer':'I do not have confirmed information. You can ask your caregiver.'}
    current=[f for f in found if datetime.fromisoformat(f['valid_until'])>at]
    if not current: return {'status':'stale','answer':'That information may be outdated. Please check with your caregiver.'}
    if len({f['value'] for f in current})>1: return {'status':'conflicting','answer':'I have conflicting information. Please check with your caregiver.'}
    f=current[0];return {'status':'confirmed','answer':f['value'],'source':f['source'],'updated_at':f['updated_at']}
@app.get('/api/device/memory',dependencies=[Depends(device)])
def memory(topic:str): return lookup(topic)
@app.get('/portal.js')
def script(): return FileResponse(ROOT/'web/portal.js',media_type='application/javascript')

class PersonalFact(BaseModel):
    topic: str = Field(min_length=1,max_length=80)
    value: str = Field(min_length=1,max_length=300)
    valid_until: datetime
    approved: bool = False

@app.get('/api/facts',dependencies=[Depends(caregiver)])
def list_facts():
    with db() as c: facts=[json.loads(r[0]) for r in c.execute('SELECT payload FROM facts')]
    return [{**f,'status':('unapproved' if not f['approved'] else lookup(f['topic'])['status'])} for f in facts]

def save_fact(p:PersonalFact,id=None):
    if p.valid_until.tzinfo is None: raise HTTPException(422,'Expiry must include a timezone')
    f=p.model_dump(mode='json'); f.update(id=id or secrets.token_hex(8),topic=p.topic.strip(),value=p.value.strip(),source='Fictional caregiver',updated_at=stamp())
    if not f['topic'] or not f['value']: raise HTTPException(422,'Topic and information are required')
    with db() as c:
        if id and not c.execute('SELECT 1 FROM facts WHERE id=?',(id,)).fetchone(): raise HTTPException(404,'Not found')
        c.execute('INSERT INTO facts VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload',(f['id'],json.dumps(f)))
    return f
@app.post('/api/facts',dependencies=[Depends(caregiver)])
def create_fact(p:PersonalFact): return save_fact(p)
@app.put('/api/facts/{id}',dependencies=[Depends(caregiver)])
def update_fact(id:str,p:PersonalFact): return save_fact(p,id)
@app.delete('/api/facts/{id}',dependencies=[Depends(caregiver)])
def delete_fact(id:str):
    with db() as c: c.execute('DELETE FROM facts WHERE id=?',(id,))
    return {'ok':True}

@app.get('/healthz')
def health():
    with db() as c: c.execute('SELECT 1 FROM meta LIMIT 1').fetchone()
    return {'status':'ok','storage':'sqlite','mode':'fictional-demo'}
