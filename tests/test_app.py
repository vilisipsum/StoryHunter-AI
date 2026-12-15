import os,tempfile,unittest
tmp=tempfile.TemporaryDirectory()
os.environ['STORYHUNTER_DATA']=tmp.name
os.environ['STORYHUNTER_TOKEN']='test-token'
from app import app, AGENT_TOKEN, DEFAULT_VOICE, conn, init_db
import json
from video import validate_scenes

class StudioTests(unittest.TestCase):
    def setUp(self):
        self.c=app.test_client()
        self.h={'Authorization':'Bearer test-token'}
    def test_auth(self):
        self.assertEqual(self.c.get('/api/state').status_code,401)
        self.assertEqual(self.c.get('/api/state',headers=self.h).status_code,200)
    def test_state_exposes_default_narrator(self):
        state=self.c.get('/api/state',headers=self.h).json
        self.assertEqual(state['settings']['default_voice'],DEFAULT_VOICE)
    def test_legacy_approval_keeps_basic_voice(self):
        legacy={'title':'Legacy','status':'FICTION','scenes':[{'headline':'First','narration':'Once upon a time.'}]}
        with conn() as c:
            c.execute("INSERT INTO stories(id,title,source,url,status,metrics,draft,approved,created,updated) VALUES (?,?,?,?,?,?,?,?,?,?)",
                ('voice-legacy','Legacy','Original fiction','','FICTION','{}',json.dumps(legacy),1,0,0))
        try:
            init_db()
            s=next(x for x in self.c.get('/api/state',headers=self.h).json['stories'] if x['id']=='voice-legacy')
            self.assertTrue(s['approved'])
            self.assertEqual(s['draft']['voice'],'espeak:en-us')
        finally:
            with conn() as c:
                c.execute('DELETE FROM stories WHERE id=?',('voice-legacy',))
    def test_home(self):
        self.assertIn(b'StoryHunter',self.c.get('/').data)
    def test_import_requires_rights(self):
        r=self.c.post('/api/import',json={'leads':[]},headers=self.h)
        self.assertEqual(r.status_code,400)
    def test_import_dedup(self):
        d={'authorized':True,'leads':[{'title':'Test','source':'Authorized import','url':'https://example.org/test'}]}
        self.assertEqual(self.c.post('/api/import',json=d,headers=self.h).json['added'],1)
        self.assertEqual(self.c.post('/api/import',json=d,headers=self.h).json['added'],0)
    def test_review_gate(self):
        s=next(x for x in self.c.get('/api/state',headers=self.h).json['stories'] if x['id']=='demo')
        self.assertEqual(self.c.post('/api/stories/demo/approve',json={'confirmed':False,'revision':s['revision']},headers=self.h).status_code,400)
    def test_agent_cannot_approve(self):
        r=self.c.post('/api/stories/demo/approve',json={'confirmed':True,'revision':0},headers={'Authorization':'Bearer '+AGENT_TOKEN})
        self.assertEqual(r.status_code,403)
    def test_json_object_required(self):
        self.assertEqual(self.c.post('/api/import',json=[],headers=self.h).status_code,400)
    def test_batch_confirmation(self):
        self.assertEqual(self.c.post('/api/pipeline',json={'count':1},headers=self.h).status_code,400)
    def test_scene_validation(self):
        with self.assertRaises(ValueError):validate_scenes({'status':'FICTION','title':'Test','scenes':[]})
if __name__=='__main__':unittest.main()
