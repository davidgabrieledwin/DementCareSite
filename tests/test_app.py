import sys, os, tempfile, unittest
from pathlib import Path
from datetime import timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app as a
from fastapi.testclient import TestClient

class DemoTests(unittest.TestCase):
 def test_end_to_end(self):
  with tempfile.TemporaryDirectory() as td:
   a.DB=Path(td)/'test.sqlite3'
   with TestClient(a.app) as c:
    h={'Authorization':'Bearer '+a.CAREGIVER_KEY}
    self.assertEqual(c.get('/').status_code,200)
    self.assertEqual(c.get('/api/overview').status_code,401)
    self.assertEqual(len(c.get('/api/overview',headers=h).json()['reminders']),4)
    p={'title':'Test meal','category':'Meal','time':a.now().astimezone(a.TZ).strftime('%H:%M'),'repeat':'Every day','mode':'Visual only','enabled':True}
    res=c.post('/api/reminders',headers=h,json=p); self.assertEqual(res.status_code,200,res.text); rid=res.json()['id']
    self.assertEqual(c.post('/api/reminders',headers=h,json={**p,'category':'Medication'}).status_code,422)
    code=c.post('/api/pairing-code',headers=h).json()['code']; token=c.post('/api/pair',json={'code':code}).json()['token']; d={'Authorization':'Bearer '+token}
    self.assertEqual(c.post('/api/pair',json={'code':code}).status_code,403)
    a.schedule_tick(); a.schedule_tick()
    ev=[e for e in c.get('/api/device/state',headers=d).json()['events'] if e['reminder_id']==rid]; self.assertEqual(len(ev),1)
    eid=ev[0]['id']; self.assertEqual(c.post('/api/device/events/'+eid,headers=d,json={'status':'displayed'}).status_code,200)
    self.assertEqual(c.post('/api/device/events/'+eid,headers=d,json={'status':'acknowledged'}).status_code,200)
    self.assertEqual(c.get('/api/device/memory?topic=daughter%20visit',headers=d).json()['status'],'confirmed')
    self.assertEqual(c.get('/api/device/memory?topic=unknown',headers=d).json()['status'],'unavailable')
    self.assertEqual(a.lookup('daughter visit',a.now()+timedelta(days=2))['status'],'stale')
    with a.db() as db:
     import json
     f=json.loads(db.execute('SELECT payload FROM facts').fetchone()[0]); f.update(id='f2',value='Another visit time'); db.execute('INSERT INTO facts VALUES(?,?)',('f2',json.dumps(f)))
    self.assertEqual(a.lookup('daughter visit')['status'],'conflicting')
    fact={'topic':'family home','value':'Fictional home information','valid_until':(a.now()+timedelta(days=1)).isoformat(),'approved':True}
    self.assertEqual(c.post('/api/facts',json=fact).status_code,401)
    f=c.post('/api/facts',headers=h,json=fact).json(); fid=f['id']
    self.assertEqual(a.lookup('family home')['status'],'confirmed')
    self.assertEqual(c.put('/api/facts/'+fid,headers=h,json={**fact,'approved':False}).status_code,200)
    self.assertEqual(a.lookup('family home')['status'],'unavailable')
    self.assertEqual(c.delete('/api/facts/'+fid,headers=h).status_code,200)
    self.assertEqual(c.put('/api/reminders/'+rid,headers=h,json={**p,'enabled':False}).status_code,200)
    self.assertEqual(c.delete('/api/reminders/'+rid,headers=h).status_code,200)
    self.assertTrue(any(e['status']=='acknowledged' for e in c.get('/api/overview',headers=h).json()['events']))
if __name__=='__main__': unittest.main()
