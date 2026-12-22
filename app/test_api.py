import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import server,os,secrets


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        switch=patch.object(server,'DB',Path(tmp.name)/'reviews.db')
        switch.start()
        self.addCleanup(switch.stop)
        env=patch.dict(os.environ,RELAY_PASSWORD=secrets.token_urlsafe(24),DATABASE_URL='',GROQ_API_KEY='fixture')
        env.start()
        self.addCleanup(env.stop)
        server.storage.initialize(server.DB)
        self.api=TestClient(server.app)
        self.addCleanup(self.api.close)
        self.assertEqual(self.api.get('/api/workspace').status_code,401)
        self.assertEqual(self.api.post('/api/login',json={'password':os.environ['RELAY_PASSWORD']}).status_code,200)

    def test_public_demo(self):
        self.assertEqual(self.post(note='private example').status_code,200)
        self.api.post('/api/logout',json={})
        self.assertTrue(self.api.get('/api/session').json()['demo'])
        with patch.object(server.storage,'connect',side_effect=AssertionError):
            response=self.api.get('/api/demo')
        self.assertEqual(response.status_code,200)
        data=response.json()
        self.assertTrue(data['guest'])
        self.assertEqual(len(data['cases']),500)
        self.assertNotIn('private example',response.text)
        self.assertEqual((data['runs'],data['events'],data['groq']),([],[],False))
        self.assertEqual(self.api.get('/api/workspace').status_code,401)
        self.assertEqual(self.post().status_code,401)
        with patch.object(server.live,'infer') as mock:
            self.assertEqual(self.api.post('/api/cases/D04/infer',json={'version':0}).status_code,401)
            mock.assert_not_called()

    def test_disable_demo(self):
        with patch.dict(os.environ,RELAY_PUBLIC_DEMO='0'):
            self.assertFalse(self.api.get('/api/session').json()['demo'])
            self.assertEqual(self.api.get('/api/demo').status_code,403)
            self.assertEqual(self.api.get('/api/workspace').status_code,200)

    def test_logout(self):
        self.api.post('/api/logout',json={})
        self.assertEqual(self.post().status_code,401)
        self.assertEqual(self.api.post('/api/login',json={'password':'wrong'}).status_code,401)

    def test_live(self):
        for cid,review in [('D04','ok'),('D05','uncertain')]:
            with patch.object(server.agents,'chat',side_effect=[(cid+'|billing|B1|peer=posted',1,10,5),(cid+'|'+review,1,10,5)]):
                r=self.api.post('/api/cases/'+cid+'/infer',json={'version':0})
                self.assertEqual(r.json()['accepted'],cid=='D04')
                self.assertEqual(self.post(cid=cid).status_code,409)
                saved=self.api.post('/api/cases/'+cid+'/review',json=dict(action='approve',version=0,run=r.json()['seq']))
                self.assertEqual(saved.json()['route'],'billing' if cid=='D04' else 'human')

    def test_provider_error(self):
        with patch.object(server.agents,'chat',side_effect=RuntimeError):
            self.assertEqual(self.api.post('/api/cases/D04/infer',json={'version':0}).status_code,502)
            self.assertEqual(self.api.get('/api/workspace').json()['runs'],[])

    def test_origin(self):
        self.assertEqual(self.api.post('/api/logout',json={},headers={'Origin':'https://example.com'}).status_code,403)

    def post(self,action='approve',version=0,note='',cid='D04'):
        return self.api.post(f'/api/cases/{cid}/review',json=dict(action=action,version=version,note=note))

    def test_stale(self):
        self.assertEqual(self.post().json()['route'],'billing')
        self.assertEqual(self.post().status_code,409)
        self.assertEqual(self.post('reopen',1).status_code,200)
        self.assertEqual(self.post('reject',2,'check evidence').json()['route'],'human')
        self.assertEqual(len(self.api.get('/api/workspace').json()['events']),3)

    def test_invalid(self):
        self.assertEqual(self.post('reject',note='   ').status_code,422)
        self.assertEqual(self.post('reopen').status_code,409)
        self.assertEqual(self.post(cid='missing').status_code,404)
        self.assertEqual(self.post('pay').status_code,422)

    def test_read(self):
        data=self.api.get('/api/workspace').json()
        self.assertEqual(len(data['cases']),500)
        self.assertEqual(data['events'],[])
        self.assertEqual(self.api.get('/.env').status_code,404)
        self.assertEqual(self.api.get('/static/app.js').status_code,200)
        self.assertEqual(self.post(cid='D54').json()['route'],'human')


if __name__=='__main__':unittest.main()
